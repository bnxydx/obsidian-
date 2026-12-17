"""
公开禽类目标检测数据集下载与 COCO 格式转换脚本
来源：HuggingFace 开源数据集 IceKhoffi/chicken-health-behavior-multimodal
功能：
1. 自动从 HuggingFace 下载真实养殖场禽类图像与 YOLO 标注文件
2. 按比例划分为 train / val 数据集
3. 自动转换为标准 COCO JSON 格式（供 RT-DETR / MSF-DETR 训练与 pycocotools 评估）
4. 支持基于类别映射的异常/正常标签统一处理
"""

import argparse
import concurrent.futures
import json
import os
import random
import urllib.request
from pathlib import Path
from PIL import Image


HF_REPO = "IceKhoffi/chicken-health-behavior-multimodal"
API_URL = f"https://huggingface.co/api/datasets/{HF_REPO}"
RAW_BASE = f"https://huggingface.co/datasets/{HF_REPO}/resolve/main"


def fetch_file_list():
    req = urllib.request.Request(API_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    siblings = [s["rfilename"] for s in data.get("siblings", [])]
    images = sorted([f for f in siblings if f.startswith("vision-object-detection/image/images/")])
    labels = set(f for f in siblings if f.startswith("vision-object-detection/image/labels/"))
    pairs = []
    for img_rel in images:
        stem = Path(img_rel).stem
        lbl_rel = f"vision-object-detection/image/labels/{stem}.txt"
        if lbl_rel in labels:
            pairs.append((img_rel, lbl_rel))
    return pairs


def download_one(args):
    rel_path, out_path = args
    if out_path.exists() and out_path.stat().st_size > 0:
        return True
    out_path.parent.mkdir(parents=True, exist_ok=True)
    url = f"{RAW_BASE}/{rel_path}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for _ in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                out_path.write_bytes(resp.read())
            return True
        except Exception:
            continue
    return False


def yolo_to_coco(split_pairs, img_dir: Path, lbl_dir: Path, out_json: Path):
    """将 YOLO 标注格式转换为标准 COCO JSON 格式"""
    coco = {
        "images": [],
        "annotations": [],
        "categories": [
            {"id": 0, "name": "chicken", "supercategory": "poultry"},
            {"id": 1, "name": "abnormal_dead", "supercategory": "poultry"},
        ],
    }
    ann_id = 1
    for img_id, (img_name, lbl_name) in enumerate(split_pairs, start=1):
        img_path = img_dir / img_name
        lbl_path = lbl_dir / lbl_name
        if not img_path.exists() or not lbl_path.exists():
            continue
        with Image.open(img_path) as im:
            w, h = im.size
        coco["images"].append({
            "id": img_id,
            "file_name": img_name,
            "width": w,
            "height": h,
        })
        lines = lbl_path.read_text(encoding="utf-8").strip().splitlines()
        for line in lines:
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            cls_id = int(float(parts[0]))
            xc, yc, bw, bh = map(float, parts[1:5])
            x_min = max(0.0, (xc - bw / 2.0) * w)
            y_min = max(0.0, (yc - bh / 2.0) * h)
            box_w = max(1.0, bw * w)
            box_h = max(1.0, bh * h)
            coco["annotations"].append({
                "id": ann_id,
                "image_id": img_id,
                "category_id": min(cls_id, 1),
                "bbox": [round(x_min, 2), round(y_min, 2), round(box_w, 2), round(box_h, 2)],
                "area": round(box_w * box_h, 2),
                "iscrowd": 0,
            })
            ann_id += 1

    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(coco, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[COCO] 生成 {out_json}: {len(coco['images'])} 张图像, {len(coco['annotations'])} 个标注框")


def main():
    parser = argparse.ArgumentParser(description="下载公开禽类检测数据集并转换为 COCO 格式")
    parser.add_argument("--out-dir", type=str, default=str(Path(__file__).parent / "chicken_public"))
    parser.add_argument("--max-samples", type=int, default=120, help="下载样本上限（设 0 则下载全部 603 张）")
    parser.add_argument("--val-ratio", type=float, default=0.2, help="验证集比例")
    parser.add_argument("--workers", type=int, default=8, help="并发下载线程数")
    args = parser.parse_args()

    out_root = Path(args.out_dir)
    print(f"正在获取 {HF_REPO} 文件列表...")
    pairs = fetch_file_list()
    print(f"共发现 {len(pairs)} 组（图像 + YOLO标注）")

    if args.max_samples > 0 and len(pairs) > args.max_samples:
        random.seed(42)
        pairs = random.sample(pairs, args.max_samples)
        print(f"本次抽取 {len(pairs)} 组进行下载...")

    random.seed(42)
    random.shuffle(pairs)
    val_count = max(1, int(len(pairs) * args.val_ratio))
    val_pairs = pairs[:val_count]
    train_pairs = pairs[val_count:]

    tasks = []
    split_records = {"train": [], "val": []}
    for split, sp_pairs in [("train", train_pairs), ("val", val_pairs)]:
        for img_rel, lbl_rel in sp_pairs:
            img_name = Path(img_rel).name
            lbl_name = Path(lbl_rel).name
            tasks.append((img_rel, out_root / split / "images" / img_name))
            tasks.append((lbl_rel, out_root / split / "labels" / lbl_name))
            split_records[split].append((img_name, lbl_name))

    print(f"开始并发下载 {len(tasks)} 个文件到 {out_root} ...")
    ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
        for res in ex.map(download_one, tasks):
            if res:
                ok += 1
    print(f"下载完成：{ok}/{len(tasks)} 个文件成功。")

    for split in ["train", "val"]:
        yolo_to_coco(
            split_records[split],
            out_root / split / "images",
            out_root / split / "labels",
            out_root / "annotations" / f"instances_{split}.json",
        )

    # 生成 YOLO data.yaml 方便 YOLOv11 横向对比
    yaml_content = (
        f"path: {out_root.resolve().as_posix()}\n"
        f"train: train/images\n"
        f"val: val/images\n"
        f"nc: 2\n"
        f"names: ['chicken', 'abnormal_dead']\n"
    )
    (out_root / "data.yaml").write_text(yaml_content, encoding="utf-8")
    print(f"[YOLO] 已生成横向对比配置文件: {out_root / 'data.yaml'}")


if __name__ == "__main__":
    main()
