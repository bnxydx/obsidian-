# MSF-DETR 密集笼养环境异常禽只检测系统 —— 完整技术实现文档

> **文档定位**：本技术文档面向本科毕业设计《基于改进RT-DETR的密集笼养环境异常禽只检测系统》，详细说明如何基于**完全公开的数据集**，在现有 `yoloapp` 项目基础上完成从**数据下载转换 $\rightarrow$ MSF-DETR 算法核心实现 $\rightarrow$ 消融与对比实验 $\rightarrow$ ONNX 剪枝导出 $\rightarrow$ Django 平台集成**的完整工程闭环。

---

## 一、 为什么该方案 100% 可以完整实现？

您之前已经完成了基于 **YOLOv11 + SiameseNet + Django** 的基础原型系统（`yoloapp/utils/yolo_detector.py`、`yoloapp/SiameseNet/`、`yoloapp/views.py`），这说明您已经具备了完整的系统前后端框架与工程闭环。

本次毕设升级的核心是将**检测主干从“YOLOv11 + 外部孪生网络双阶段拼接”升级为“单阶段端到端 MSF-DETR（改进 RT-DETRv2）”**，具体可行性保障如下：
1. **公开数据完全可获取**：通过 HuggingFace 与 Roboflow Universe 开源数据，无需使用内部私有数据即可构建规范的 COCO JSON 标注数据集（已在本目录下为您编写了自动下载与格式转换脚本）。
2. **算法模块化且可消融**：MSF-DETR 的三大核心改进（$P_2$ 浅层高分辨率特征增强、轻量化多尺度注意力、训练期 SupCon 对比投影分支）均已封装为独立 PyTorch `nn.Module`，支持通过命令行参数一键开启/关闭，可直接输出完整的消融实验对比表。
3. **推理无缝对接原系统**：新增的 `yoloapp/utils/msf_detector.py`（`MSFDETRDetector`）与原 `YoloDetector` 保持完全一致的返回字典接口（`success`, `predicted_image_path`, `predicted_image_url`, `score`, `detected_objects`, `detection_count`），可直接接入原有 Django 巡检业务与告警记录。

---

## 二、 目录结构说明

在 `C:\D\obsidian笔记\毕设\msf_detr\` 下已构建完整独立的算法与实验工程目录：

```text
毕设/
└── msf_detr/                     # 毕设核心算法与实验工程目录
    ├── TECHNICAL_GUIDE.md        # 本完整技术实现文档
    ├── train.py                  # 端到端训练与逐级消融实验脚本
    ├── eval_and_export.py        # 精度/FPS评估、SupCon剪枝与 ONNX 导出验证脚本
    ├── msf_detector.py           # MSF-DETR 检测器（可直接复制到 yoloapp/utils/ 接入 Django）
    ├── models/
    │   ├── __init__.py
    │   └── msf_detr.py           # MSF-DETR 网络架构、三大创新模块与联合损失函数
    ├── datasets/
    │   ├── download_public_dataset.py  # HuggingFace 公开数据集下载与 COCO/YOLO 转换脚本
    │   └── chicken_public/             # 自动下载并转换好的公开禽类数据集
    │       ├── train/ (images, labels)
    │       ├── val/   (images, labels)
    │       ├── annotations/ (instances_train.json, instances_val.json)
    │       └── data.yaml               # 供 YOLOv11 横向对比使用的配置文件
    └── weights/                  # 训练产出的 .pth 权重与剪枝后的 .onnx 模型
```

---

## 三、 硬件算力与环境配置说明（重要）

经检测，您当前电脑配备了 **NVIDIA GeForce RTX 5060 Ti (16GB 显存)**，硬件算力非常充裕，完全足以支撑 `640×640` 分辨率、万级规模数据集的快速训练与 TensorRT 导出。

**需要注意的环境细节**：
当前 `C:\D\py_code\pj\demo\.venv` 中安装的 PyTorch 版本为 `2.8.0+cpu`（仅启用了 CPU）。虽然本套代码已兼容 CPU 跑通流程测试，但为了在正式实验中获得 **20~30 倍的训练加速**，建议您在终端中激活 `.venv` 后安装对应的 CUDA 版 PyTorch：

```powershell
# 激活虚拟环境
C:\D\py_code\pj\demo\.venv\Scripts\Activate.ps1

# 卸载 CPU 版并安装 CUDA 版 PyTorch（以 cu128 为例，适配 RTX 50 系列显卡）
pip uninstall -y torch torchvision
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu128

# 验证 GPU 是否成功激活
python -c "import torch; print('CUDA:', torch.cuda.is_available(), torch.cuda.get_device_name(0))"
```

---

## 四、 公开数据集下载、扩充与组织方案

### 4.1 已集成自动下载的公开数据集
脚本 `datasets/download_public_dataset.py` 会从 HuggingFace 开源仓库 `IceKhoffi/chicken-health-behavior-multimodal` 自动拉取真实养殖场图像与边界框标注，并同时生成：
1. **COCO JSON 格式**（`annotations/instances_train.json`、`instances_val.json`）：供 **MSF-DETR / RT-DETR** 训练；
2. **YOLO 格式 + `data.yaml`**：供 **YOLOv11** 进行同数据集公平横向对比。

如需下载该仓库**全部 603 张**图像，只需执行：
```powershell
C:\D\py_code\pj\demo\.venv\Scripts\python.exe C:\D\obsidian笔记\毕设\msf_detr\datasets\download_public_dataset.py --max-samples 0
```

### 4.2 补充“死禽/病禽”公开数据集（用于构建二分类正负样本）
在正式毕设训练时，建议再从 **Roboflow Universe** 导出以下专攻死禽的数据集（网页端点击 `Download Dataset -> COCO JSON` 即可）：
1. **Poultry Detection for Counter**（约 7,452 张，含 `Dead chicken`、`Sick Chicken`、`Chicken`）：  
   https://universe.roboflow.com/mohamed-f-abdelshafie/poultry-detection-for-counter
2. **Dead Chicken Count**（专注死禽计数，适合补充死禽正样本）：  
   https://universe.roboflow.com/chakeur/dead-chicken-count-8l8zw

将下载后的 JSON 与图像合并后，映射为两类：
* `0`: `chicken`（正常/休眠趴卧活禽）
* `1`: `abnormal_dead`（异常/死病禽）

### 4.3 小目标 Copy-Paste 合成增强
在 `train.py` 的 `ChickenCOCODataset` 中已内置**小目标局部缩放粘贴增强**：在训练时以 30% 概率随机裁剪目标并等比缩小至 $18\times18 \sim 28\times28$ 像素，重新贴回图像空余区域并追加标注框，低成本模拟笼网缝隙中面积 $<32\times32$ 的极端小目标。

---

## 五、 MSF-DETR 核心算法代码实现解析

所有核心模块均位于 `msf_detr/models/msf_detr.py`：

### 5.1 创新点 1：浅层高分辨率特征增强（`ShallowHighResEnhancer`）
* **解决痛点**：死禽被健康鸡只压覆时仅露出局部羽毛或鸡爪，深层特征（`P4/P5`）经过 16 倍、32 倍下采样后空间纹理信息基本丢失。
* **实现逻辑**：提取骨干网络 1/4 步长的浅层特征 `C2`（对于 $640\times640$ 输入，分辨率为 $160\times160$），经 $1\times1$ 降维与深度可分离下采样后，与 `C3` 特征在通道维度拼接并执行残差融合，强化微小边缘与局部轮廓。

### 5.2 创新点 2：轻量化多尺度注意力融合（`LightweightMSAttention`）
* **解决痛点**：层叠铁丝笼网反光产生规则网格状伪边缘，密集鸡体粘连造成特征混淆。
* **实现逻辑**：
  1. **通道自适应注意力**：通过全局平均池化 + 两层 $1\times1$ 卷积计算通道权重，抑制杂乱羽毛背景噪声；
  2. **多方向条状空间注意力**：并行使用 `3×3`、`1×5`、`5×1` 深度可分离卷积提取局部与水平/垂直条状上下文，精准感知并过滤铁丝网直线网格反光干扰。

### 5.3 创新点 3：训练期 SupCon 细粒度对比分支与推理期无损剪枝
* **解决痛点**：死禽与休眠趴卧活禽外观高度相似，常规 BCE/Focal 线性分类头易产生大量误报（FPR 高）。
* **实现逻辑**：
  1. **训练阶段**：在 Transformer Decoder 输出的物体特征 `hs` 上并联 2 层 MLP 投影头 `SupConProjectionHead`，输出 128 维 $L_2$ 归一化向量，计算监督对比损失 `SupConLoss`：
     $$\mathcal{L}_{total} = \lambda_{box}\mathcal{L}_{box} + \lambda_{cls}\mathcal{L}_{cls} + \lambda_{metric}\mathcal{L}_{SupCon}$$
     强制在潜特征空间中拉近“死禽-死禽”距离、推远“死禽-休眠活禽”距离。
  2. **推理与导出阶段**：调用 `model.prune_metric_head()` 直接将 `self.metric_proj` 置为 `None`，在导出 ONNX / TensorRT 部署时**零额外参数、零额外计算耗时**。

---

## 六、 实验运行与验证命令手册

### 6.1 逐级消融实验（Ablation Study）
通过控制开关即可一键完成论文所需的 4 组消融实验：

```powershell
cd C:\D\obsidian笔记\毕设\msf_detr

# 1. Baseline（基础 RT-DETR 架构：关闭 P2、多尺度注意力、SupCon）
python train.py --no-p2 --no-ms-attn --no-supcon --epochs 50 --img-size 640 --save-dir weights/exp0_baseline

# 2. Exp-1（Baseline + P2 浅层高分辨率增强）
python train.py --no-ms-attn --no-supcon --epochs 50 --img-size 640 --save-dir weights/exp1_p2

# 3. Exp-2（Baseline + P2 + 轻量化多尺度注意力）
python train.py --no-supcon --epochs 50 --img-size 640 --save-dir weights/exp2_p2_attn

# 4. Exp-3（完整 MSF-DETR：全部三大创新模块开启）
python train.py --epochs 50 --img-size 640 --save-dir weights/exp3_msf_detr
```

### 6.2 模型评估、无损剪枝与 ONNX 导出验证
```powershell
python eval_and_export.py --weights weights/exp3_msf_detr/best_msf_detr.pth --img-size 640
```
执行后将自动打印：
* 训练态 vs 剪枝推理态的参数量对比（验证 SupCon 投影头剥离效果）；
* 验证集 `Precision`、`Recall`、小目标 `Recall_Small` 与 `FPS`；
* 导出 `weights/msf_detr_pruned.onnx` 并完成 ONNX Runtime 推理一致性校验。

### 6.3 与原 YOLOv11 模型横向对比
直接利用本脚本生成的 `datasets/chicken_public/data.yaml`，即可用同一批数据训练 YOLOv11 进行公平对比：
```powershell
yolo detect train data=datasets/chicken_public/data.yaml model=../../weight/yolo11n.pt epochs=50 imgsz=640
```

---

## 七、 与原 Django 巡检系统（`yoloapp`）对接方式

在 `C:\D\py_code\pj\demo\yoloapp\views.py` 中，原本调用 `YoloDetector` 的位置只需替换为 `MSFDETRDetector` 即可完成系统级升级：

```python
# 原代码：
# from .utils.yolo_detector import YoloDetector
# detector = YoloDetector(weight_name='last.pt')

# 升级为 MSF-DETR：
from .utils.msf_detector import MSFDETRDetector
detector = MSFDETRDetector(weight_name='best_msf_detr.pth', img_size=640)

result = detector.predict_image(image_path, save=True, conf=0.35)
```
返回的数据结构完全一致，无需改动前端 HTML 模板（`detect_upload.html`、`detect_records.html`）及数据库模型（`DetectImgModel`）。
