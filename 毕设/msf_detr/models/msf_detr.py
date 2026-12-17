"""
MSF-DETR (Multi-Scale Fine-grained DETR) 核心网络结构实现
基于 RT-DETRv2 架构思想，面向密集笼养环境异常禽只检测任务提出三大核心改进：
1. 浅层高分辨率特征增强 (ShallowHighResEnhancer)：引入 P2 (stride=4) 特征保留微小暴露细节
2. 轻量化多尺度注意力融合 (LightweightMSAttention)：抑制铁丝笼网反光伪边缘并聚焦重度遮挡区域
3. 训练期监督对比度量分支 (SupConProjectionHead + SupConLoss)：拉大死禽与休眠活禽特征距离，推理期可无损剪枝剥离
"""

from typing import Dict, List, Optional, Tuple
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision.models import resnet18, resnet34, resnet50, ResNet18_Weights, ResNet34_Weights, ResNet50_Weights


# ==============================================================================
# 工具函数：边界框格式转换与 GIoU 计算
# ==============================================================================

def box_cxcywh_to_xyxy(x: torch.Tensor) -> torch.Tensor:
    cx, cy, w, h = x.unbind(-1)
    b = [(cx - 0.5 * w), (cy - 0.5 * h), (cx + 0.5 * w), (cy + 0.5 * h)]
    return torch.stack(b, dim=-1)


def box_xyxy_to_cxcywh(x: torch.Tensor) -> torch.Tensor:
    x0, y0, x1, y1 = x.unbind(-1)
    b = [(x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0), (y1 - y0)]
    return torch.stack(b, dim=-1)


def generalized_box_iou(boxes1: torch.Tensor, boxes2: torch.Tensor) -> torch.Tensor:
    """计算两组 xyxy 格式边界框的 GIoU 矩阵 [N, M]"""
    area1 = (boxes1[:, 2] - boxes1[:, 0]).clamp(min=0) * (boxes1[:, 3] - boxes1[:, 1]).clamp(min=0)
    area2 = (boxes2[:, 2] - boxes2[:, 0]).clamp(min=0) * (boxes2[:, 3] - boxes2[:, 1]).clamp(min=0)

    lt = torch.max(boxes1[:, None, :2], boxes2[None, :, :2])
    rb = torch.min(boxes1[:, None, 2:], boxes2[None, :, 2:])
    wh = (rb - lt).clamp(min=0)
    inter = wh[:, :, 0] * wh[:, :, 1]
    union = area1[:, None] + area2[None, :] - inter + 1e-6
    iou = inter / union

    lt_c = torch.min(boxes1[:, None, :2], boxes2[None, :, :2])
    rb_c = torch.max(boxes1[:, None, 2:], boxes2[None, :, 2:])
    wh_c = (rb_c - lt_c).clamp(min=0)
    area_c = wh_c[:, :, 0] * wh_c[:, :, 1] + 1e-6
    return iou - (area_c - union) / area_c


# ==============================================================================
# 创新点 1：浅层高分辨率特征增强模块 (P2 -> P3 几何细节补偿)
# ==============================================================================

class ShallowHighResEnhancer(nn.Module):
    """
    将 1/4 分辨率浅层特征 P2 与 1/8 分辨率特征 P3 融合，
    保留鸡爪、局部羽毛等面积 < 32x32 像素的微小暴露几何纹理。
    """

    def __init__(self, c2_dim: int, c3_dim: int, hidden_dim: int):
        super().__init__()
        self.proj_p2 = nn.Sequential(
            nn.Conv2d(c2_dim, hidden_dim, kernel_size=1, bias=False),
            nn.BatchNorm2d(hidden_dim),
            nn.SiLU(inplace=True),
        )
        # 使用带步长深度可分离卷积将 P2 无损下采样至 P3 尺度
        self.down_p2 = nn.Sequential(
            nn.Conv2d(hidden_dim, hidden_dim, kernel_size=3, stride=2, padding=1, groups=hidden_dim, bias=False),
            nn.Conv2d(hidden_dim, hidden_dim, kernel_size=1, bias=False),
            nn.BatchNorm2d(hidden_dim),
            nn.SiLU(inplace=True),
        )
        self.proj_p3 = nn.Sequential(
            nn.Conv2d(c3_dim, hidden_dim, kernel_size=1, bias=False),
            nn.BatchNorm2d(hidden_dim),
            nn.SiLU(inplace=True),
        )
        self.fuse = nn.Sequential(
            nn.Conv2d(hidden_dim * 2, hidden_dim, kernel_size=3, padding=1, bias=False),
            nn.BatchNorm2d(hidden_dim),
            nn.SiLU(inplace=True),
        )

    def forward(self, c2: torch.Tensor, c3: torch.Tensor) -> torch.Tensor:
        p2_feat = self.down_p2(self.proj_p2(c2))
        p3_feat = self.proj_p3(c3)
        if p2_feat.shape[-2:] != p3_feat.shape[-2:]:
            p2_feat = F.interpolate(p2_feat, size=p3_feat.shape[-2:], mode="bilinear", align_corners=False)
        return self.fuse(torch.cat([p2_feat, p3_feat], dim=1)) + p3_feat


# ==============================================================================
# 创新点 2：轻量化多尺度注意力融合模块 (抗笼网反光与密集遮挡)
# ==============================================================================

class LightweightMSAttention(nn.Module):
    """
    结合通道自适应权重与多方向条状/空洞空间注意力：
    - 1x5 与 5x1 条状卷积有效感知并抑制铁丝笼网的高频网格伪边缘
    - 通道注意力增强死禽局部语义响应，弱化背景羽毛干扰
    """

    def __init__(self, channels: int, reduction: int = 8):
        super().__init__()
        mid = max(channels // reduction, 16)
        self.channel_att = nn.Sequential(
            nn.AdaptiveAvgPool2d(1),
            nn.Conv2d(channels, mid, kernel_size=1, bias=False),
            nn.SiLU(inplace=True),
            nn.Conv2d(mid, channels, kernel_size=1, bias=False),
            nn.Sigmoid(),
        )
        # 多尺度局部与条状空间上下文提取
        self.dw_3x3 = nn.Conv2d(channels, channels, kernel_size=3, padding=1, groups=channels, bias=False)
        self.dw_1x5 = nn.Conv2d(channels, channels, kernel_size=(1, 5), padding=(0, 2), groups=channels, bias=False)
        self.dw_5x1 = nn.Conv2d(channels, channels, kernel_size=(5, 1), padding=(2, 0), groups=channels, bias=False)
        self.spatial_gate = nn.Sequential(
            nn.Conv2d(channels, 1, kernel_size=1, bias=False),
            nn.Sigmoid(),
        )
        self.out_proj = nn.Sequential(
            nn.Conv2d(channels, channels, kernel_size=1, bias=False),
            nn.BatchNorm2d(channels),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        ca = self.channel_att(x)
        x_ca = x * ca
        ms_ctx = self.dw_3x3(x_ca) + self.dw_1x5(x_ca) + self.dw_5x1(x_ca)
        sa = self.spatial_gate(ms_ctx)
        return x + self.out_proj(x_ca * sa)


# ==============================================================================
# 创新点 3：训练期细粒度监督对比投影头与 SupCon Loss (推理期可零损耗剪枝)
# ==============================================================================

class SupConProjectionHead(nn.Module):
    """两层 MLP 度量投影头，将 Decoder 目标特征映射至 L2 归一化超球面"""

    def __init__(self, in_dim: int, proj_dim: int = 128):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, in_dim),
            nn.ReLU(inplace=True),
            nn.Linear(in_dim, proj_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return F.normalize(self.net(x), dim=-1)


class SupConLoss(nn.Module):
    """
    监督对比损失 (Supervised Contrastive Loss)
    在特征潜空间中拉近同类目标（死禽-死禽、休眠活禽-休眠活禽），推远异类目标，降低误报率。
    """

    def __init__(self, temperature: float = 0.07):
        super().__init__()
        self.temperature = temperature

    def forward(self, features: torch.Tensor, labels: torch.Tensor) -> torch.Tensor:
        """
        Args:
            features: [N, D] 已 L2 归一化的目标特征向量
            labels: [N] 对应目标的真实类别标签
        """
        device = features.device
        n = features.shape[0]
        if n <= 1:
            return features.sum() * 0.0

        labels = labels.contiguous().view(-1, 1)
        mask = torch.eq(labels, labels.T).float().to(device)
        # 排除自身对比
        logits_mask = torch.ones_like(mask) - torch.eye(n, device=device)
        mask = mask * logits_mask

        # 若当前 batch 中不存在任何同类正样本对，返回 0 损失
        pos_per_row = mask.sum(dim=1)
        valid_rows = pos_per_row > 0
        if not valid_rows.any():
            return features.sum() * 0.0

        sim = torch.matmul(features, features.T) / self.temperature
        # 数值稳定性：减去每行最大值
        sim_max, _ = torch.max(sim * logits_mask + (-1e9) * (1 - logits_mask), dim=1, keepdim=True)
        logits = sim - sim_max.detach()

        exp_logits = torch.exp(logits) * logits_mask
        log_prob = logits - torch.log(exp_logits.sum(dim=1, keepdim=True) + 1e-8)

        mean_log_prob_pos = (mask * log_prob).sum(dim=1) / pos_per_row.clamp(min=1.0)
        loss = -mean_log_prob_pos[valid_rows].mean()
        return loss


# ==============================================================================
# MSF-DETR 主网络架构 (Backbone + Hybrid Encoder + Decoder + Dual Heads)
# ==============================================================================

class MultiScaleBackbone(nn.Module):
    """提取 C2, C3, C4, C5 多尺度特征图"""

    def __init__(self, backbone_name: str = "resnet18", pretrained: bool = False):
        super().__init__()
        if backbone_name == "resnet18":
            weights = ResNet18_Weights.DEFAULT if pretrained else None
            net = resnet18(weights=weights)
            self.out_dims = [64, 128, 256, 512]
        elif backbone_name == "resnet34":
            weights = ResNet34_Weights.DEFAULT if pretrained else None
            net = resnet34(weights=weights)
            self.out_dims = [64, 128, 256, 512]
        elif backbone_name == "resnet50":
            weights = ResNet50_Weights.DEFAULT if pretrained else None
            net = resnet50(weights=weights)
            self.out_dims = [256, 512, 1024, 2048]
        else:
            raise ValueError(f"Unsupported backbone: {backbone_name}")

        self.stem = nn.Sequential(net.conv1, net.bn1, net.relu, net.maxpool)
        self.layer1 = net.layer1  # C2 (stride 4)
        self.layer2 = net.layer2  # C3 (stride 8)
        self.layer3 = net.layer3  # C4 (stride 16)
        self.layer4 = net.layer4  # C5 (stride 32)

    def forward(self, x: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        x = self.stem(x)
        c2 = self.layer1(x)
        c3 = self.layer2(c2)
        c4 = self.layer3(c3)
        c5 = self.layer4(c4)
        return c2, c3, c4, c5


class MSFDETR(nn.Module):
    """
    MSF-DETR 端到端多尺度细粒度目标检测网络
    支持通过 use_p2 / use_ms_attn / use_supcon 开关无缝开展逐级消融实验
    """

    def __init__(
        self,
        num_classes: int = 2,
        backbone_name: str = "resnet18",
        pretrained_backbone: bool = False,
        hidden_dim: int = 256,
        num_queries: int = 100,
        num_encoder_layers: int = 1,
        num_decoder_layers: int = 3,
        use_p2: bool = True,
        use_ms_attn: bool = True,
        use_supcon: bool = True,
    ):
        super().__init__()
        self.num_classes = num_classes
        self.hidden_dim = hidden_dim
        self.num_queries = num_queries
        self.use_p2 = use_p2
        self.use_ms_attn = use_ms_attn
        self.use_supcon = use_supcon

        self.backbone = MultiScaleBackbone(backbone_name, pretrained=pretrained_backbone)
        c2_dim, c3_dim, c4_dim, c5_dim = self.backbone.out_dims

        # 1. 浅层特征投影 / P2 高分辨率增强
        if self.use_p2:
            self.p2_enhancer = ShallowHighResEnhancer(c2_dim, c3_dim, hidden_dim)
        else:
            self.proj_p3 = nn.Conv2d(c3_dim, hidden_dim, kernel_size=1)
        self.proj_p4 = nn.Conv2d(c4_dim, hidden_dim, kernel_size=1)
        self.proj_p5 = nn.Conv2d(c5_dim, hidden_dim, kernel_size=1)

        # 2. Hybrid Encoder: AIFI (对 P5 进行单尺度 Transformer 交互) + 轻量化多尺度注意力融合
        encoder_layer = nn.TransformerEncoderLayer(
            d_model=hidden_dim, nhead=8, dim_feedforward=hidden_dim * 4, dropout=0.1, batch_first=True
        )
        self.aifi_encoder = nn.TransformerEncoder(encoder_layer, num_layers=num_encoder_layers)

        if self.use_ms_attn:
            self.ms_attn_p3 = LightweightMSAttention(hidden_dim)
            self.ms_attn_p4 = LightweightMSAttention(hidden_dim)
            self.ms_attn_p5 = LightweightMSAttention(hidden_dim)

        # CCFM 跨尺度特征融合 (Top-Down + Bottom-Up)
        self.td_conv4 = nn.Conv2d(hidden_dim * 2, hidden_dim, kernel_size=3, padding=1)
        self.td_conv3 = nn.Conv2d(hidden_dim * 2, hidden_dim, kernel_size=3, padding=1)
        self.bu_down3 = nn.Conv2d(hidden_dim, hidden_dim, kernel_size=3, stride=2, padding=1)
        self.bu_conv4 = nn.Conv2d(hidden_dim * 2, hidden_dim, kernel_size=3, padding=1)

        # 3. Transformer Decoder & Object Queries
        self.query_embed = nn.Embedding(num_queries, hidden_dim)
        decoder_layer = nn.TransformerDecoderLayer(
            d_model=hidden_dim, nhead=8, dim_feedforward=hidden_dim * 4, dropout=0.1, batch_first=True
        )
        self.decoder = nn.TransformerDecoder(decoder_layer, num_layers=num_decoder_layers)

        # 4. 检测输出头 + 训练期度量投影头
        self.cls_head = nn.Linear(hidden_dim, num_classes)
        self.bbox_head = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim),
            nn.ReLU(inplace=True),
            nn.Linear(hidden_dim, 4),
            nn.Sigmoid(),
        )

        # 仅在训练期保留的 SupCon 度量投影头
        self.metric_proj: Optional[nn.Module] = (
            SupConProjectionHead(hidden_dim, proj_dim=128) if use_supcon else None
        )

    def prune_metric_head(self):
        """
        推理部署剪枝接口：
        直接剥离训练期 SupCon 度量投影分支，确保 ONNX / TensorRT 推理阶段零额外参数与算力开销。
        """
        self.metric_proj = None
        self.use_supcon = False

    def _build_2d_sincos_pos(self, h: int, w: int, device: torch.device) -> torch.Tensor:
        y_embed = torch.linspace(-1, 1, h, device=device).unsqueeze(1).repeat(1, w)
        x_embed = torch.linspace(-1, 1, w, device=device).unsqueeze(0).repeat(h, 1)
        pos = torch.stack([x_embed, y_embed], dim=-1).reshape(1, h * w, 2)
        # 简单线性映射到 hidden_dim 保持结构轻量与 ONNX 兼容
        freqs = torch.arange(self.hidden_dim // 4, device=device, dtype=torch.float32)
        freqs = 1.0 / (10000 ** (freqs / max(self.hidden_dim // 4, 1)))
        x_sin = torch.sin(pos[..., 0:1] * freqs)
        x_cos = torch.cos(pos[..., 0:1] * freqs)
        y_sin = torch.sin(pos[..., 1:2] * freqs)
        y_cos = torch.cos(pos[..., 1:2] * freqs)
        return torch.cat([x_sin, x_cos, y_sin, y_cos], dim=-1)

    def forward(self, images: torch.Tensor) -> Dict[str, torch.Tensor]:
        b = images.shape[0]
        c2, c3, c4, c5 = self.backbone(images)

        p3 = self.p2_enhancer(c2, c3) if self.use_p2 else self.proj_p3(c3)
        p4 = self.proj_p4(c4)
        p5 = self.proj_p5(c5)

        # AIFI: 对深层 P5 特征进行全局自注意力交互
        _, _, h5, w5 = p5.shape
        pos5 = self._build_2d_sincos_pos(h5, w5, p5.device)
        p5_flat = p5.flatten(2).transpose(1, 2) + pos5
        p5_enc = self.aifi_encoder(p5_flat).transpose(1, 2).reshape(b, self.hidden_dim, h5, w5)

        # 轻量化多尺度注意力抑制背景网格干扰
        if self.use_ms_attn:
            p3 = self.ms_attn_p3(p3)
            p4 = self.ms_attn_p4(p4)
            p5_enc = self.ms_attn_p5(p5_enc)

        # Top-down FPN 融合
        p5_up = F.interpolate(p5_enc, size=p4.shape[-2:], mode="bilinear", align_corners=False)
        f4 = F.silu(self.td_conv4(torch.cat([p4, p5_up], dim=1)))
        f4_up = F.interpolate(f4, size=p3.shape[-2:], mode="bilinear", align_corners=False)
        f3 = F.silu(self.td_conv3(torch.cat([p3, f4_up], dim=1)))

        # Bottom-up PAN 聚合
        f3_down = self.bu_down3(f3)
        if f3_down.shape[-2:] != f4.shape[-2:]:
            f3_down = F.interpolate(f3_down, size=f4.shape[-2:], mode="bilinear", align_corners=False)
        f4_out = F.silu(self.bu_conv4(torch.cat([f4, f3_down], dim=1)))

        # 拼接多尺度 Memory 送入 Decoder
        mem3 = f3.flatten(2).transpose(1, 2)
        mem4 = f4_out.flatten(2).transpose(1, 2)
        mem5 = p5_enc.flatten(2).transpose(1, 2)
        memory = torch.cat([mem3, mem4, mem5], dim=1)

        queries = self.query_embed.weight.unsqueeze(0).repeat(b, 1, 1)
        hs = self.decoder(tgt=queries, memory=memory)

        pred_logits = self.cls_head(hs)
        pred_boxes = self.bbox_head(hs)

        out: Dict[str, torch.Tensor] = {
            "pred_logits": pred_logits,
            "pred_boxes": pred_boxes,
        }
        if self.training and self.metric_proj is not None:
            out["proj_feats"] = self.metric_proj(hs)
        return out


# ==============================================================================
# 端到端匈牙利匹配与多任务联合损失函数 (Detection + SupCon)
# ==============================================================================

class MSFDETRCriterion(nn.Module):
    """联合优化总损失：L_total = λ_box * L_box + λ_cls * L_cls + λ_metric * L_SupCon"""

    def __init__(
        self,
        num_classes: int = 2,
        lambda_cls: float = 2.0,
        lambda_l1: float = 5.0,
        lambda_giou: float = 2.0,
        lambda_metric: float = 0.5,
    ):
        super().__init__()
        self.num_classes = num_classes
        self.lambda_cls = lambda_cls
        self.lambda_l1 = lambda_l1
        self.lambda_giou = lambda_giou
        self.lambda_metric = lambda_metric
        self.supcon = SupConLoss(temperature=0.07)

    @torch.no_grad()
    def _match_one(
        self, pred_logits: torch.Tensor, pred_boxes: torch.Tensor, gt_labels: torch.Tensor, gt_boxes: torch.Tensor
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        """对单张图像执行最小代价二分匹配"""
        num_gt = gt_labels.shape[0]
        if num_gt == 0:
            empty = torch.empty(0, dtype=torch.long, device=pred_logits.device)
            return empty, empty

        prob = pred_logits.sigmoid()
        cost_cls = -prob[:, gt_labels]
        cost_l1 = torch.cdist(pred_boxes, gt_boxes, p=1)
        cost_giou = -generalized_box_iou(box_cxcywh_to_xyxy(pred_boxes), box_cxcywh_to_xyxy(gt_boxes))
        cost_matrix = 2.0 * cost_cls + 5.0 * cost_l1 + 2.0 * cost_giou

        try:
            from scipy.optimize import linear_sum_assignment
            row_ind, col_ind = linear_sum_assignment(cost_matrix.cpu().numpy())
            return (
                torch.as_tensor(row_ind, dtype=torch.long, device=pred_logits.device),
                torch.as_tensor(col_ind, dtype=torch.long, device=pred_logits.device),
            )
        except ImportError:
            # 纯 PyTorch 贪心匹配兜底，避免缺少 scipy 时报错
            matched_q, matched_g = [], []
            used_q = set()
            for g in range(num_gt):
                col = cost_matrix[:, g].clone()
                for uq in used_q:
                    col[uq] = 1e9
                q = int(torch.argmin(col).item())
                used_q.add(q)
                matched_q.append(q)
                matched_g.append(g)
            return (
                torch.as_tensor(matched_q, dtype=torch.long, device=pred_logits.device),
                torch.as_tensor(matched_g, dtype=torch.long, device=pred_logits.device),
            )

    def forward(
        self, outputs: Dict[str, torch.Tensor], targets: List[Dict[str, torch.Tensor]]
    ) -> Dict[str, torch.Tensor]:
        pred_logits = outputs["pred_logits"]  # [B, Q, C]
        pred_boxes = outputs["pred_boxes"]    # [B, Q, 4]
        b, q, c = pred_logits.shape

        cls_targets = torch.zeros((b, q, c), device=pred_logits.device, dtype=pred_logits.dtype)
        matched_pred_boxes = []
        matched_gt_boxes = []
        matched_proj_feats = []
        matched_labels = []

        for i in range(b):
            gt_labels = targets[i]["labels"]
            gt_boxes = targets[i]["boxes"]
            idx_q, idx_g = self._match_one(pred_logits[i], pred_boxes[i], gt_labels, gt_boxes)
            if idx_q.numel() > 0:
                cls_targets[i, idx_q, gt_labels[idx_g]] = 1.0
                matched_pred_boxes.append(pred_boxes[i, idx_q])
                matched_gt_boxes.append(gt_boxes[idx_g])
                if "proj_feats" in outputs:
                    matched_proj_feats.append(outputs["proj_feats"][i, idx_q])
                    matched_labels.append(gt_labels[idx_g])

        # Focal-style BCE classification loss
        loss_cls = F.binary_cross_entropy_with_logits(pred_logits, cls_targets, reduction="mean") * q

        if matched_pred_boxes:
            src_boxes = torch.cat(matched_pred_boxes, dim=0)
            tgt_boxes = torch.cat(matched_gt_boxes, dim=0)
            loss_l1 = F.l1_loss(src_boxes, tgt_boxes, reduction="mean")
            giou = torch.diag(generalized_box_iou(box_cxcywh_to_xyxy(src_boxes), box_cxcywh_to_xyxy(tgt_boxes)))
            loss_giou = (1.0 - giou).mean()
        else:
            loss_l1 = pred_boxes.sum() * 0.0
            loss_giou = pred_boxes.sum() * 0.0

        loss_box = self.lambda_l1 * loss_l1 + self.lambda_giou * loss_giou

        if matched_proj_feats:
            feats = torch.cat(matched_proj_feats, dim=0)
            lbls = torch.cat(matched_labels, dim=0)
            loss_supcon = self.supcon(feats, lbls)
        else:
            loss_supcon = pred_logits.sum() * 0.0

        total_loss = self.lambda_cls * loss_cls + loss_box + self.lambda_metric * loss_supcon
        return {
            "loss_total": total_loss,
            "loss_cls": loss_cls.detach(),
            "loss_box": loss_box.detach(),
            "loss_supcon": loss_supcon.detach(),
        }
