"""
MSF-DETR 训练与逐级消融实验脚本
支持：
1. 标准 COCO JSON 数据集读取与预处理
2. 小目标随机缩放/粘贴增强（模拟笼网缝隙微小暴露目标）
3. 一键消融开关（--no-p2 / --no-ms-attn / --no-supcon）
4. 自动保存最优权重与训练日志
"""

import argparse
import json
import random
import time
from pathlib import Path
from typing import Dict, List, Tuple

import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset
import torchvision.transforms.functional as TF

from models.msf_detr import MSFDETR, MSFDETRCriterion


class ChickenCOCODataset(Dataset):
    """标准 COCO 格式禽类目标检测数据集加载器"""

    def __init__(
        self,
        img_dir: Path,
        ann_file: Path,
        img_size: int = 640,
        augment: bool = True,
        small_obj_aug: bool = True,
    ):
        self.img_dir = Path(img_dir)
        self.img_size = img_size
        self.augment = augment
        self.small_obj_aug = small_obj_aug

        coco = json.loads(Path(ann_file).read_text(encoding="utf-8"))
        self.images = coco["images"]
        self.img_to_anns: Dict[int, List[dict]] = {im["id"]: [] for im in self.images}
        for ann in coco["annotations"]:
            if ann["image_id"] in self.img_to_anns:
                self.img_to_anns[ann["image_id"]].append(ann)

    def __len__(self) -> int:
        return len(self.images)

    def __getitem__(self, idx: int) -> Tuple[torch.Tensor, Dict[str, torch.Tensor]]:
        info = self.images[idx]
        img_path = self.img_dir / info["file_name"]
        img = Image.open(img_path).convert("RGB")
        orig_w, orig_h = img.size

        anns = self.img_to_anns.get(info["id"], [])
        boxes = []
        labels = []
        for ann in anns:
            x, y, w, h = ann["bbox"]
            if w <= 1 or h <= 1:
                continue
            # 归一化为 cx, cy, w, h ∈ [0, 1]
            cx = (x + w / 2.0) / orig_w
            cy = (y + h / 2.0) / orig_h
            nw = w / orig_w
            nh = h / orig_h
            boxes.append([cx, cy, nw, nh])
            labels.append(int(ann["category_id"]))

        # 数据增强：随机水平翻转
        if self.augment and random.random() < 0.5:
            img = TF.hflip(img)
            for b in boxes:
                b[0] = 1.0 - b[0]

        # 尺度缩放至目标尺寸
        img = img.resize((self.img_size, self.img_size), Image.BILINEAR)
        tensor_img = TF.to_tensor(img)
        tensor_img = TF.normalize(tensor_img, mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])

        # 小目标随机局部遮挡/微缩增强（模拟笼养缝隙中的极小目标）
        if self.augment and self.small_obj_aug and len(boxes) > 0 and random.random() < 0.3:
            # 随机选取一个目标裁剪并缩小粘贴到空余区域，构造 <32x32 样本
            src_idx = random.randrange(len(boxes))
            cx, cy, nw, nh = boxes[src_idx]
            x1 = max(0, int((cx - nw / 2) * self.img_size))
            y1 = max(0, int((cy - nh / 2) * self.img_size))
            x2 = min(self.img_size, int((cx + nw / 2) * self.img_size))
            y2 = min(self.img_size, int((cy + nh / 2) * self.img_size))
            if x2 - x1 > 16 and y2 - y1 > 16:
                patch = tensor_img[:, y1:y2, x1:x2]
                small_size = random.randint(18, 28)
                small_patch = torch.nn.functional.interpolate(
                    patch.unsqueeze(0), size=(small_size, small_size), mode="bilinear", align_corners=False
                ).squeeze(0)
                px = random.randint(0, self.img_size - small_size)
                py = random.randint(0, self.img_size - small_size)
                tensor_img[:, py : py + small_size, px : px + small_size] = small_patch
                boxes.append([
                    (px + small_size / 2) / self.img_size,
                    (py + small_size / 2) / self.img_size,
                    small_size / self.img_size,
                    small_size / self.img_size,
                ])
                labels.append(labels[src_idx])

        target = {
            "boxes": torch.tensor(boxes, dtype=torch.float32) if boxes else torch.zeros((0, 4), dtype=torch.float32),
            "labels": torch.tensor(labels, dtype=torch.long) if labels else torch.zeros((0,), dtype=torch.long),
        }
        return tensor_img, target


def collate_fn(batch):
    imgs = torch.stack([b[0] for b in batch], dim=0)
    targets = [b[1] for b in batch]
    return imgs, targets


def evaluate_loss(model, criterion, loader, device):
    model.eval()
    total_loss = 0.0
    steps = 0
    with torch.no_grad():
        for imgs, targets in loader:
            imgs = imgs.to(device)
            targets = [{k: v.to(device) for k, v in t.items()} for t in targets]
            outputs = model(imgs)
            losses = criterion(outputs, targets)
            total_loss += losses["loss_total"].item()
            steps += 1
    return total_loss / max(steps, 1)


def main():
    parser = argparse.ArgumentParser(description="MSF-DETR 训练与消融实验脚本")
    parser.add_argument("--data-root", type=str, default=str(Path(__file__).parent / "datasets" / "chicken_public"))
    parser.add_argument("--backbone", type=str, default="resnet18", choices=["resnet18", "resnet34", "resnet50"])
    parser.add_argument("--img-size", type=int, default=320, help="输入尺寸（正式实验推荐 640，快速验证可用 320）")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=4)
    parser.add_argument("--lr", type=float, default=1e-4)
    parser.add_argument("--no-p2", action="store_true", help="消融开关：关闭 P2 浅层高分辨率增强")
    parser.add_argument("--no-ms-attn", action="store_true", help="消融开关：关闭轻量化多尺度注意力")
    parser.add_argument("--no-supcon", action="store_true", help="消融开关：关闭 SupCon 细粒度对比分支")
    parser.add_argument("--save-dir", type=str, default=str(Path(__file__).parent / "weights"))
    args = parser.parse_args()

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"[MSF-DETR] 运行设备: {device} | img_size={args.img_size}")
    print(
        f"[消融配置] P2浅层增强={not args.no_p2} | 多尺度注意力={not args.no_ms_attn} | SupCon度量分支={not args.no_supcon}"
    )

    data_root = Path(args.data_root)
    train_ds = ChickenCOCODataset(
        data_root / "train" / "images",
        data_root / "annotations" / "instances_train.json",
        img_size=args.img_size,
        augment=True,
    )
    val_ds = ChickenCOCODataset(
        data_root / "val" / "images",
        data_root / "annotations" / "instances_val.json",
        img_size=args.img_size,
        augment=False,
    )
    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True, collate_fn=collate_fn)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size, shuffle=False, collate_fn=collate_fn)

    model = MSFDETR(
        num_classes=2,
        backbone_name=args.backbone,
        use_p2=not args.no_p2,
        use_ms_attn=not args.no_ms_attn,
        use_supcon=not args.no_supcon,
    ).to(device)

    criterion = MSFDETRCriterion(num_classes=2).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(args.epochs, 1))

    save_dir = Path(args.save_dir)
    save_dir.mkdir(parents=True, exist_ok=True)
    best_val = float("inf")

    for epoch in range(1, args.epochs + 1):
        model.train()
        t0 = time.time()
        meter = {"total": 0.0, "cls": 0.0, "box": 0.0, "supcon": 0.0}
        for imgs, targets in train_loader:
            imgs = imgs.to(device)
            targets = [{k: v.to(device) for k, v in t.items()} for t in targets]

            optimizer.zero_grad()
            outputs = model(imgs)
            losses = criterion(outputs, targets)
            losses["loss_total"].backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), max_norm=0.1)
            optimizer.step()

            meter["total"] += losses["loss_total"].item()
            meter["cls"] += losses["loss_cls"].item()
            meter["box"] += losses["loss_box"].item()
            meter["supcon"] += losses["loss_supcon"].item()

        scheduler.step()
        n = max(len(train_loader), 1)
        val_loss = evaluate_loss(model, criterion, val_loader, device)
        dt = time.time() - t0
        print(
            f"Epoch [{epoch}/{args.epochs}] ({dt:.1f}s) | "
            f"Train Total={meter['total']/n:.4f} (cls={meter['cls']/n:.4f}, box={meter['box']/n:.4f}, supcon={meter['supcon']/n:.4f}) | "
            f"Val Loss={val_loss:.4f}"
        )

        ckpt = {
            "epoch": epoch,
            "model_state": model.state_dict(),
            "args": vars(args),
            "val_loss": val_loss,
        }
        torch.save(ckpt, save_dir / "last_msf_detr.pth")
        if val_loss < best_val:
            best_val = val_loss
            torch.save(ckpt, save_dir / "best_msf_detr.pth")

    print(f"训练结束！最优权重已保存至: {save_dir / 'best_msf_detr.pth'}")


if __name__ == "__main__":
    main()
