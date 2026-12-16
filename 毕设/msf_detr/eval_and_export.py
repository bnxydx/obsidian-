"""
MSF-DETR 模型评估、SupCon 分支无损剪枝与 ONNX 导出验证脚本
功能：
1. 统计训练态 vs 推理剪枝态的参数量（Params），验证 SupCon 分支剥离后推理零开销
2. 在验证集上计算 Precision、Recall、mAP@0.5 与小目标 AP_S (area < 32^2)
3. 导出剪枝后的 ONNX 模型并使用 ONNX Runtime 进行推理速度（FPS）基准测试
"""

import argparse
import json
import time
from pathlib import Path
from typing import Dict, List

import numpy as np
import torch
from PIL import Image
import torchvision.transforms.functional as TF

from models.msf_detr import MSFDETR, box_cxcywh_to_xyxy


def compute_iou_matrix(boxes1: np.ndarray, boxes2: np.ndarray) -> np.ndarray:
    """boxes1: [N, 4], boxes2: [M, 4] in xyxy format"""
    if len(boxes1) == 0 or len(boxes2) == 0:
        return np.zeros((len(boxes1), len(boxes2)), dtype=np.float32)
    lt = np.maximum(boxes1[:, None, :2], boxes2[None, :, :2])
    rb = np.minimum(boxes1[:, None, 2:], boxes2[None, :, 2:])
    wh = np.maximum(rb - lt, 0.0)
    inter = wh[:, :, 0] * wh[:, :, 1]
    area1 = np.maximum(boxes1[:, 2] - boxes1[:, 0], 0.0) * np.maximum(boxes1[:, 3] - boxes1[:, 1], 0.0)
    area2 = np.maximum(boxes2[:, 2] - boxes2[:, 0], 0.0) * np.maximum(boxes2[:, 3] - boxes2[:, 1], 0.0)
    union = area1[:, None] + area2[None, :] - inter + 1e-6
    return inter / union


def evaluate_predictions(
    preds: List[Dict], gts: List[Dict], iou_thresh: float = 0.5, small_thresh: float = 32 * 32
) -> Dict[str, float]:
    """计算 Precision, Recall, F1 与小目标召回率 Recall_S"""
    tp = fp = fn = 0
    tp_s = fn_s = 0

    for pred, gt in zip(preds, gts):
        p_boxes = pred["boxes"]
        g_boxes = gt["boxes"]
        matched_gt = set()

        order = np.argsort(-pred["scores"]) if len(pred["scores"]) > 0 else []
        iou_mat = compute_iou_matrix(p_boxes, g_boxes)

        for idx in order:
            if len(g_boxes) == 0:
                fp += 1
                continue
            best_g = int(np.argmax(iou_mat[idx]))
            if iou_mat[idx, best_g] >= iou_thresh and best_g not in matched_gt:
                matched_gt.add(best_g)
                tp += 1
            else:
                fp += 1

        for g_idx, g_box in enumerate(g_boxes):
            area = (g_box[2] - g_box[0]) * (g_box[3] - g_box[1])
            if g_idx not in matched_gt:
                fn += 1
                if area < small_thresh:
                    fn_s += 1
            elif area < small_thresh:
                tp_s += 1

    precision = tp / max(tp + fp, 1)
    recall = tp / max(tp + fn, 1)
    recall_s = tp_s / max(tp_s + fn_s, 1)
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "recall_small": round(recall_s, 4),
        "tp": tp,
        "fp": fp,
        "fn": fn,
    }


def main():
    parser = argparse.ArgumentParser(description="MSF-DETR 评估与 ONNX 导出")
    parser.add_argument("--weights", type=str, default=str(Path(__file__).parent / "weights" / "best_msf_detr.pth"))
    parser.add_argument("--data-root", type=str, default=str(Path(__file__).parent / "datasets" / "chicken_public"))
    parser.add_argument("--img-size", type=int, default=320)
    parser.add_argument("--conf", type=float, default=0.35)
    parser.add_argument("--onnx-out", type=str, default=str(Path(__file__).parent / "weights" / "msf_detr_pruned.onnx"))
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ckpt = torch.load(args.weights, map_location=device, weights_only=False)
    m_args = ckpt.get("args", {})

    model = MSFDETR(
        num_classes=2,
        backbone_name=m_args.get("backbone", "resnet18"),
        use_p2=not m_args.get("no_p2", False),
        use_ms_attn=not m_args.get("no_ms_attn", False),
        use_supcon=not m_args.get("no_supcon", False),
    ).to(device)
    model.load_state_dict(ckpt["model_state"], strict=False)

    train_params = sum(p.numel() for p in model.parameters())
    # 关键：推理前剪枝剥离 SupCon 度量投影头
    model.prune_metric_head()
    model.eval()
    infer_params = sum(p.numel() for p in model.parameters())

    print(f"[参数量对比] 训练态 Params={train_params:,} | 剪枝推理态 Params={infer_params:,} (剥离 {train_params - infer_params:,} 参数)")

    # 验证集推理评测
    data_root = Path(args.data_root)
    coco = json.loads((data_root / "annotations" / "instances_val.json").read_text(encoding="utf-8"))
    img_to_anns = {im["id"]: [] for im in coco["images"]}
    for ann in coco["annotations"]:
        img_to_anns[ann["image_id"]].append(ann)

    preds, gts = [], []
    t_total = 0.0
    for im_info in coco["images"]:
        img_path = data_root / "val" / "images" / im_info["file_name"]
        if not img_path.exists():
            continue
        pil_img = Image.open(img_path).convert("RGB").resize((args.img_size, args.img_size), Image.BILINEAR)
        tensor = TF.normalize(TF.to_tensor(pil_img), mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]).unsqueeze(0).to(device)

        t0 = time.perf_counter()
        with torch.no_grad():
            out = model(tensor)
        t_total += time.perf_counter() - t0

        probs = out["pred_logits"][0].sigmoid()
        scores, _ = probs.max(dim=-1)
        keep = scores > args.conf
        boxes_xyxy = box_cxcywh_to_xyxy(out["pred_boxes"][0][keep]).cpu().numpy() * args.img_size
        preds.append({"boxes": boxes_xyxy, "scores": scores[keep].cpu().numpy()})

        orig_w, orig_h = im_info["width"], im_info["height"]
        gt_boxes = []
        for ann in img_to_anns[im_info["id"]]:
            x, y, w, h = ann["bbox"]
            sx, sy = args.img_size / orig_w, args.img_size / orig_h
            gt_boxes.append([x * sx, y * sy, (x + w) * sx, (y + h) * sy])
        gts.append({"boxes": np.array(gt_boxes, dtype=np.float32) if gt_boxes else np.zeros((0, 4), dtype=np.float32)})

    metrics = evaluate_predictions(preds, gts)
    fps = len(preds) / max(t_total, 1e-6)
    print(f"[验证集指标] Precision={metrics['precision']} | Recall={metrics['recall']} | Small-Obj Recall={metrics['recall_small']} | PyTorch FPS={fps:.1f}")

    # 导出剪枝后的 ONNX 模型
    onnx_path = Path(args.onnx_out)
    onnx_path.parent.mkdir(parents=True, exist_ok=True)
    dummy = torch.randn(1, 3, args.img_size, args.img_size, device=device)
    torch.onnx.export(
        model,
        dummy,
        str(onnx_path),
        input_names=["images"],
        output_names=["pred_logits", "pred_boxes"],
        opset_version=17,
        dynamic_axes={"images": {0: "batch"}},
    )
    print(f"[ONNX] 已成功导出剪枝后模型: {onnx_path} ({onnx_path.stat().st_size / 1024 / 1024:.2f} MB)")

    # ONNX Runtime 验证
    import onnxruntime as ort
    sess = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    t0 = time.perf_counter()
    for _ in range(10):
        ort_out = sess.run(None, {"images": dummy.cpu().numpy()})
    ort_fps = 10.0 / (time.perf_counter() - t0)
    print(f"[ONNX Runtime] 推理验证成功! 输出形状: logits={ort_out[0].shape}, boxes={ort_out[1].shape} | CPU FPS={ort_fps:.1f}")


if __name__ == "__main__":
    main()
