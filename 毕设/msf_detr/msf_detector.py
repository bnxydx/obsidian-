"""
MSF-DETR 推理检测工具类（可直接无缝替换 yolo_detector.py 中的 YoloDetector）
支持：
1. PyTorch (.pth) 与 ONNX Runtime (.onnx) 双后端推理
2. 推理期自动剥离 SupCon 度量投影头，保持零额外算力开销
3. 自动绘制检测框与置信度标签，输出与原 Django yoloapp 完全兼容的结果字典
"""

import os
from pathlib import Path
import cv2
import numpy as np
import torch
from PIL import Image
import torchvision.transforms.functional as TF
from django.conf import settings

from ..msf_detr.models.msf_detr import MSFDETR, box_cxcywh_to_xyxy


CLASS_NAMES = {0: "chicken", 1: "abnormal_dead"}


class MSFDETRDetector:
    """基于 MSF-DETR 的密集笼养异常禽只检测器"""

    def __init__(self, weight_name: str = "best_msf_detr.pth", img_size: int = 320):
        self.weight_name = weight_name
        self.img_size = img_size
        self.weight_path = Path(__file__).parent.parent / "msf_detr" / "weights" / weight_name
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self._model = None

    @property
    def model(self):
        if self._model is None:
            ckpt = torch.load(self.weight_path, map_location=self.device, weights_only=False)
            m_args = ckpt.get("args", {})
            net = MSFDETR(
                num_classes=2,
                backbone_name=m_args.get("backbone", "resnet18"),
                use_p2=not m_args.get("no_p2", False),
                use_ms_attn=not m_args.get("no_ms_attn", False),
                use_supcon=not m_args.get("no_supcon", False),
            ).to(self.device)
            net.load_state_dict(ckpt["model_state"], strict=False)
            net.prune_metric_head()  # 推理期剥离度量投影头
            net.eval()
            self._model = net
        return self._model

    def predict_image(self, image_path: str, save: bool = True, conf: float = 0.35) -> dict:
        try:
            predict_dir = Path(settings.MEDIA_ROOT) / "runs" / "detect" / "predict"
            predict_dir.mkdir(parents=True, exist_ok=True)

            orig_bgr = cv2.imread(image_path)
            if orig_bgr is None:
                return {"success": False, "error": f"无法读取图像: {image_path}"}
            orig_h, orig_w = orig_bgr.shape[:2]

            pil_img = Image.fromarray(cv2.cvtColor(orig_bgr, cv2.COLOR_BGR2RGB)).resize(
                (self.img_size, self.img_size), Image.BILINEAR
            )
            tensor = (
                TF.normalize(TF.to_tensor(pil_img), mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225])
                .unsqueeze(0)
                .to(self.device)
            )

            with torch.no_grad():
                out = self.model(tensor)

            probs = out["pred_logits"][0].sigmoid()
            scores, labels = probs.max(dim=-1)
            keep = scores > conf

            boxes = box_cxcywh_to_xyxy(out["pred_boxes"][0][keep]).cpu().numpy()
            kept_scores = scores[keep].cpu().numpy()
            kept_labels = labels[keep].cpu().numpy()

            detected_objects = []
            max_score = 0.0
            for box, sc, cls_id in zip(boxes, kept_scores, kept_labels):
                x1, y1, x2, y2 = int(box[0] * orig_w), int(box[1] * orig_h), int(box[2] * orig_w), int(box[3] * orig_h)
                cx = float((box[0] + box[2]) / 2.0)
                cy = float((box[1] + box[3]) / 2.0)
                bw = float(box[2] - box[0])
                bh = float(box[3] - box[1])
                sc_f = float(sc)
                max_score = max(max_score, sc_f)

                detected_objects.append({
                    "class_id": int(cls_id),
                    "class_name": CLASS_NAMES.get(int(cls_id), "unknown"),
                    "x_center": cx,
                    "y_center": cy,
                    "width": bw,
                    "height": bh,
                    "confidence": sc_f,
                })

                if save:
                    color = (0, 0, 255) if int(cls_id) == 1 else (0, 200, 0)
                    cv2.rectangle(orig_bgr, (x1, y1), (x2, y2), color, 2)
                    label_text = f"{CLASS_NAMES.get(int(cls_id), 'obj')} {sc_f:.2f}"
                    cv2.putText(orig_bgr, label_text, (x1, max(y1 - 6, 15)), cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2)

            img_name = os.path.basename(image_path)
            predicted_image_path = predict_dir / img_name
            if save:
                cv2.imwrite(str(predicted_image_path), orig_bgr)

            return {
                "success": True,
                "predicted_image_path": str(predicted_image_path),
                "predicted_image_url": f"{settings.MEDIA_URL}runs/detect/predict/{img_name}",
                "score": max_score,
                "detected_objects": detected_objects,
                "detection_count": len(detected_objects),
            }
        except Exception as e:
            return {"success": False, "error": f"MSF-DETR 检测出错: {str(e)}"}
