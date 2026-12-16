"""
将《开题报告 (2).docx》中原学生的车流量统计内容彻底清空，
保留学校官方表格结构与小四宋体/Times New Roman 排版格式，
替换为《基于改进RT-DETR的密集笼养异常禽只检测系统》完整开题报告内容。
"""

from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.oxml.ns import qn


DOC_PATH = Path(r"C:\D\obsidian笔记\毕设\开题报告 (2).docx")


def format_run(run, size_pt=12.0, bold=False):
    run.bold = bold
    run.font.size = Pt(size_pt)
    run.font.name = "Times New Roman"
    rPr = run._element.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        from docx.oxml import OxmlElement
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), "宋体")


def replace_paragraph_text(p, new_text: str, size_pt=12.0, bold=False):
    for r in list(p.runs):
        r._element.getparent().remove(r._element)
    run = p.add_run(new_text)
    format_run(run, size_pt=size_pt, bold=bold)


def clear_cell_paragraphs(cell):
    """清空单元格内所有段落，仅保留一个空白段落用于重新写入"""
    tc = cell._tc
    for p in list(tc.findall(qn("w:p"))):
        tc.remove(p)
    cell.add_paragraph()


def add_heading_para(cell, title: str):
    p = cell.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(2)
    r = p.add_run(title)
    format_run(r, size_pt=12.0, bold=True)
    return p


def add_body_para(cell, text: str, indent: bool = True):
    p = cell.add_paragraph()
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(2)
    if indent:
        p.paragraph_format.first_line_indent = Pt(24)
    r = p.add_run(text)
    format_run(r, size_pt=12.0, bold=False)
    return p


def main():
    doc = Document(str(DOC_PATH))

    # 1. 更新顶部基本信息（P[2], P[3], P[4]）
    replace_paragraph_text(
        doc.paragraphs[2],
        "姓名： [请填写姓名]     专业： 人工智能     所属学院： 管理科学与信息工程学院",
        size_pt=12.0,
    )
    replace_paragraph_text(
        doc.paragraphs[3],
        "拟定论文题目：      基于改进RT-DETR的密集笼养异常禽只检测系统",
        size_pt=12.0,
    )
    replace_paragraph_text(
        doc.paragraphs[4],
        "指导教师姓名： [请填写指导教师]             职称：      ",
        size_pt=12.0,
    )

    table = doc.tables[0]

    # ==========================================================================
    # 2. 填充 Row[0]：国内外研究动态、水平、存在问题、实践调研与参考文献
    # ==========================================================================
    cell0 = table.rows[0].cells[0]
    clear_cell_paragraphs(cell0)
    p_hdr0 = cell0.paragraphs[0]
    r_hdr0 = p_hdr0.add_run("所选课题国内、外的研究动态、水平、存在问题，与本人学习、社会实践、调研的关系，并附主要参考文献：")
    format_run(r_hdr0, size_pt=12.0, bold=False)

    add_heading_para(cell0, "国内外研究动态：")
    add_body_para(
        cell0,
        "随着现代规模化畜禽养殖向高密度、集约化方向发展，密集叠层笼养已成为我国家禽蛋肉生产的主流模式。在单栋容纳数万羽禽只的封闭鸡舍中，早期发现并及时清理异常/死病禽对生物安全防控至关重要。传统养殖主要依靠人工每日进舍巡查或接触式物理传感器（如脚环、测温计），但人工巡检劳动强度大、疲劳漏检率高，且频繁进舍易破坏封闭防疫体系诱发交叉感染；接触式传感器则易引起鸡群应激且维护成本高昂。因此，基于计算机视觉的非接触式自动化异常禽只检测技术，已成为精准畜牧业与智慧农业的前沿热点。"
    )
    add_body_para(
        cell0,
        "国外在精准畜牧业视觉监测领域起步较早，技术路线从早期基于 HSV/Lab 色彩空间、形态学与光流法的传统数字图像处理，逐步演进至 Faster R-CNN、YOLO 系列等深度学习目标检测网络。近年来（2022 年至今），随着 Transformer 架构在视觉领域的突破，国外团队开始探索 DETR、Deformable-DETR、RT-DETR 等端到端检测器在密集动物场景中的表征能力，并构建了 ChickenVerse、PIO 等大规模多任务公开基准数据集。国内则主要聚焦于我国特有的 3~8 层立体密集叠层笼养场景，重点围绕巡检机器人搭载工业相机开展轻量化模型剪裁、笼网遮挡特征补偿及热红外融合等研究，整体呈现从散养简单场景向高密复杂笼养场景、从离线服务器向低时延边缘端部署演进的趋势。"
    )

    add_heading_para(cell0, "国内外研究水平：")
    add_body_para(
        cell0,
        "国外已形成较为完善的公开基准与多任务评估体系，ChickenVerse、PIO 等权威数据集标注规模突破十万级实例，在开阔平养或中低密度场景下的活禽/死禽检测精度已达到较高工业可用水平。国内在复杂工业级多层笼养环境的算法定制与边缘端落地方面处于前沿水平，针对光照不均、粉尘附着、叠层笼网干扰等问题提出了诸多注意力增强与轻量化改进方案；但在端到端实时 Transformer（如 RT-DETR）面向微小暴露目标、重度遮挡与细粒度相似样本的专用优化方面，仍有较大提升空间。"
    )

    add_heading_para(cell0, "存在问题：")
    add_body_para(cell0, "（1）浅层微小暴露特征易丢失（小目标漏检）：死禽常深陷笼角或被健康同伴踩踏压覆，监控画面中仅暴露单只鸡爪或局部羽毛（像素面积常小于 32×32），现有深层网络多次下采样极易导致小目标细节丢失。", indent=False)
    add_body_para(cell0, "（2）铁丝笼网与鸡群密集粘连遮挡（背景伪边缘干扰）：层叠式鸡舍广泛采用镀锌铁丝网，补光灯下易产生高频网格高光伪边缘，加之鸡群高密度重叠堆叠，传统局部卷积缺乏长距离拓扑推理能力，易导致检测框割裂或漂移。", indent=False)
    add_body_para(cell0, "（3）死禽与休眠趴卧活禽高度相似（细粒度误报）：健康活禽缩颈闭目、趴卧打盹时，在宏观轮廓与羽色上与刚死亡禽只极为相似，常规线性分类头（BCE/Focal Loss）决策边界松散，极易产生假阳性误报。", indent=False)
    add_body_para(cell0, "（4）高精度端到端检测与边缘实时部署的矛盾：原生 Transformer 计算开销较大，如何在不增加推理阶段计算耗时和参数量的前提下注入细粒度判别能力，并导出 ONNX/TensorRT 实现高帧率实时检测，仍需深入攻关。", indent=False)

    add_heading_para(cell0, "与本人学习、社会实践、调研的关系：")
    add_body_para(
        cell0,
        "本选题与本人人工智能专业所学的《计算机视觉》、《深度学习》、《数字图像处理》等核心课程高度契合，能够将卷积神经网络、Transformer 自注意力机制与度量学习理论应用于实际智慧农业工程问题。在社会实践与养殖场调研中，本人了解到多层立体笼养鸡舍单栋养殖规模大，人工进舍巡检不仅耗时费力、极易漏检，而且人员进出存在严重的生物安全带菌风险，现场传统监控仅能录像而缺乏智能预警功能。前期本人已在 PyTorch 环境下跑通 YOLOv11 与 RT-DETR 基线，并熟悉 COCO JSON 数据格式与评测协议，为本课题的算法改进与系统实现奠定了扎实基础。"
    )

    add_heading_para(cell0, "主要参考文献：")
    refs = [
        "[1] ZHAO Y, LV W, XU S, et al. DETRs Beat YOLOs on Real-time Object Detection[C]//CVPR, 2024: 16965-16974.",
        "[2] LV W, HUANG H, ZHAO Y, et al. RT-DETRv2: Improved Real-Time DEtection TRansformer with Superior Bag-of-Freebies[J]. arXiv:2407.17140, 2024.",
        "[3] KHOSLA P, TETERWAK P, WANG C, et al. Supervised Contrastive Learning[C]//NeurIPS, 2020, 33: 18661-18673.",
        "[4] CARION N, MASSA F, SYNNAEVE G, et al. End-to-End Object Detection with Transformers[C]//ECCV, 2020: 213-229.",
        "[5] VOJDAN A, BAREKATI F, MORADI S, et al. ChickenVerse: A Large-Scale Multi-Task Dataset and Benchmark for Broiler Welfare Monitoring[J]. Computers and Electronics in Agriculture, 2024, 219: 108785.",
        "[6] CURIAC D, STRAND D, MARTELL A, et al. PIO: A Large-Scale Dataset for Broiler Chicken Detection under Real Poultry Farming Conditions[J]. Scientific Data, 2026, 13: 114.",
        "[7] HE D, LIU D, WANG Z, et al. Automatic Detection of Dead Broilers in Cages Based on Improved YOLOv8 and Attention Mechanism[J]. Computers and Electronics in Agriculture, 2023, 211: 108032.",
        "[8] 滕光辉, 杜晓冬, 姚文祥, 等. 基于深度学习的密闭式鸡舍死禽图像识别方法[J]. 农业工程学报, 2022, 38(07): 161-168.",
        "[9] 王建平, 张凯, 李明, 等. 基于改进YOLOv7的层叠笼养死鸡轻量化目标检测算法[J]. 农业机械学报, 2023, 54(09): 245-254.",
        "[10] 刘同海, 孙博, 郑纪伟, 等. 基于轻量化卷积神经网络的笼养蛋鸡死鸡视觉识别[J]. 农业工程学报, 2021, 37(14): 153-160.",
        "[11] CHEN J, WANG Z, HUANG X, et al. Real-Time Dead Chicken Detection Algorithm in Battery Cages Based on Edge-AI Vision[J]. AgriEngineering, 2023, 5(2): 64-78.",
        "[12] ZHU X, SU W, LU L, et al. Deformable DETR: Deformable Transformers for End-to-End Object Detection[C]//ICLR, 2021.",
    ]
    for rf in refs:
        add_body_para(cell0, rf, indent=False)

    # ==========================================================================
    # 3. 填充 Row[1]：拟解决主要问题、意义、条件、方案、创新点、进度、预期成果
    # ==========================================================================
    cell1 = table.rows[1].cells[0]
    clear_cell_paragraphs(cell1)
    p_hdr1 = cell1.paragraphs[0]
    r_hdr1 = p_hdr1.add_run("课题拟解决的主要问题，在理论和应用方面的意义，完成课题的条件（包括实习单位情况），研究方案、创新点、研究进度安排、预期研究成果：")
    format_run(r_hdr1, size_pt=12.0, bold=False)

    add_heading_para(cell1, "课题拟解决的主要问题：")
    add_body_para(cell1, "本课题面向现代化密集笼养鸡舍巡检场景，在 RT-DETRv2 架构基础上提出多尺度细粒度检测算法 MSF-DETR，并构建实时检测告警系统，重点解决以下四个核心问题：")
    add_body_para(cell1, "（1）解决微小暴露特征漏检问题：引入并复用浅层 1/4 分辨率特征 P2 与 P3 融合，保留面积小于 32×32 像素的鸡爪、局部羽毛等几何纹理细节，提升小目标召回率与 AP_S。", indent=False)
    add_body_para(cell1, "（2）解决笼网反光与鸡群重度遮挡问题：在多尺度融合颈部引入轻量化通道-空间条状注意力机制（3×3、1×5、5×1 卷积），抑制镀锌铁丝网高频网格反光伪边缘并聚焦被遮挡目标。", indent=False)
    add_body_para(cell1, "（3）解决死禽与休眠活禽外观混淆误报问题：在训练期并联监督对比学习（SupCon）投影头，在潜特征空间拉大“死禽”与“休眠趴卧活禽”的特征距离，压降假阳性率（FPR）。", indent=False)
    add_body_para(cell1, "（4）解决推理加速与系统集成落地问题：推理期无损剪枝剥离辅助投影头，导出 ONNX 引擎实现高帧率推断，并集成至 Web 巡检平台实现异常红框高亮告警与记录留档。", indent=False)

    add_heading_para(cell1, "理论和应用方面的意义：")
    add_body_para(
        cell1,
        "理论意义：本课题探索了实时端到端 Transformer 检测架构在农业极端密集遮挡与微小尺度场景下的多尺度特征融合机理，同时将监督对比学习（SupCon）作为训练期可剥离辅助分支引入目标检测解耦头，提出了“训练强化判别力、推理零额外算力开销”的轻量化细粒度检测新范式。"
    )
    add_body_para(
        cell1,
        "应用意义：本系统能够实现笼养死病禽的自动化早期定位与实时告警，及时切断病原在密集鸡群中的传播链条，显著提升养殖场生物安全防控水平；同时减少人工进舍巡检频次与劳动强度，降低交叉感染风险，并依托 ONNX 轻量化部署适配低成本工控终端，具有显著的推广应用价值。"
    )

    add_heading_para(cell1, "完成课题的条件：")
    add_body_para(
        cell1,
        "硬件与环境条件：本机配备 NVIDIA GeForce RTX 5060 Ti（16GB 显存）高性能显卡，已配置 Python 3.11、PyTorch 2.8、Torchvision、ONNX 及 ONNX Runtime 开发与推理环境。数据集条件：已从 HuggingFace 公开仓库（IceKhoffi/chicken-health-behavior-multimodal）下载真实养殖场禽类图像并完成 COCO JSON 与 YOLO 双格式转换（首批试跑集含训练集 80 张/8,749 框、验证集 20 张/2,035 框，可一键扩展至全部 603 组），同时结合 Roboflow Universe 死禽数据集与 ChickenVerse 构建万级公开数据支撑。前期验证基础：已完成 MSF-DETR 核心源码编写，并跑通 1-Epoch 端到端训练与 ONNX 无损剪枝导出测试（剥离 98,688 个参数，导出 80.73 MB ONNX 模型）。"
    )

    add_heading_para(cell1, "研究方案：")
    add_body_para(cell1, "1. 算法总体设计（MSF-DETR）：", indent=False)
    add_body_para(
        cell1,
        "以 RT-DETRv2 为基线，包含：（1）MultiScaleBackbone 提取 C2~C5 多尺度特征；（2）ShallowHighResEnhancer 将 C2（1/4 分辨率）经 1×1 降维与深度可分离下采样后与 C3 残差融合，保留小目标细节；（3）LightweightMSAttention 利用通道自适应与 3×3、1×5、5×1 条状空间卷积抑制铁丝笼网网格干扰；（4）Transformer 编解码器输出 100 组目标特征后分叉为两条并行分支：主检测头（GIoU + L1 + BCE Loss）负责边界框与类别预测，训练期辅助分支 SupConProjectionHead（2 层 MLP + L2 归一化）计算 SupCon 对比损失。总损失函数为 L_total = λ_box*L_box + λ_cls*L_cls + λ_metric*L_SupCon。训练结束后调用 prune_metric_head() 直接移除投影头并导出 ONNX 模型。"
    )
    add_body_para(cell1, "2. 实验与系统软件设计：", indent=False)
    add_body_para(
        cell1,
        "（1）开展 4 组逐级消融实验（Baseline / +P2 / +MS-Attn / +SupCon），验证各模块对 AP_S、Recall 与误报率的实际贡献；（2）在统一数据集上与 YOLOv11 等代表性模型开展横向对比，并绘制 Grad-CAM 热力图与 t-SNE 特征聚类图进行可解释性分析；（3）封装基于 ONNX Runtime / PyTorch 的检测接口（msf_detector.py），接入 Web 巡检系统实现图像/视频流实时推理、死禽红框告警、置信度显示与检测记录入库。"
    )

    add_heading_para(cell1, "创新点：")
    add_body_para(cell1, "（1）P2 浅层高分辨率特征增强：弥补深层下采样导致的微小暴露特征丢失，提升密集压覆下的小目标死禽召回率。", indent=False)
    add_body_para(cell1, "（2）轻量化多尺度条状注意力机制：通过横竖条状卷积感受野有效感知并抑制镀锌铁丝笼网的反光网格伪边缘。", indent=False)
    add_body_para(cell1, "（3）训练期 SupCon 对比约束 + 推理期零开销剪枝范式：训练期拉大死禽与休眠活禽特征距离，推理导出 ONNX 时直接剥离投影头，不增加任何推理参数与耗时。", indent=False)

    add_heading_para(cell1, "研究进度安排：")
    add_body_para(cell1, "2025年11月 - 2025年12月：完成公开数据集下载扩充与 COCO/YOLO 格式转换，激活 RTX 5060 Ti CUDA 环境，跑通 RT-DETRv2 基线并完成开题答辩。", indent=False)
    add_body_para(cell1, "2026年1月 - 2026年2月：完成 P2 增强、条状注意力与 SupCon 模块全量训练与调优，于 2 月中旬做出第一个完整可运行版本。", indent=False)
    add_body_para(cell1, "2026年2月下旬 - 2026年3月：全面开展 4 组消融实验与 YOLOv11 横向对比实验，完成无损剪枝、ONNX 导出及 Web 巡检系统集成联调。", indent=False)
    add_body_para(cell1, "2026年4月 - 2026年5月：制作 Grad-CAM 与 t-SNE 可视化图集，撰写并修改毕业论文至定稿，整理工程源码与测试记录并参加毕业答辩。", indent=False)

    add_heading_para(cell1, "预期研究成果：")
    add_body_para(
        cell1,
        "最终提交：（1）MSF-DETR 完整 PyTorch 源码、最优权重及剪枝导出的 ONNX 模型；（2）标准化公开禽类融合数据集及小目标增强脚本；（3）可运行的密集笼养异常禽只检测与告警系统原型；（4）包含完整消融实验、横向对比数据及可视化分析的本科毕业设计论文与测试记录。"
    )

    # ==========================================================================
    # 4. 更新 Row[2] 指导教师意见 & Row[3] 开题评议组意见 中的题目与内容
    # ==========================================================================
    cell2 = table.rows[2].cells[0]
    clear_cell_paragraphs(cell2)
    p2_1 = cell2.paragraphs[0]
    format_run(p2_1.add_run("3．指导教师意见"), size_pt=12.0, bold=False)
    p2_2 = cell2.add_paragraph()
    p2_2.paragraph_format.first_line_indent = Pt(24)
    format_run(
        p2_2.add_run(
            "论文题目“基于改进RT-DETR的密集笼养异常禽只检测系统”，选题为人工智能专业计算机视觉方向的课题。"
            "项目内容为基于改进 RT-DETRv2 实现密集笼养环境下的异常禽只小目标检测、多尺度注意力融合与细粒度特征学习，"
            "难度合适，前期已完成公开数据集转换与算法试跑验证，学生能够在预定的时间内完成该论文的设计，具有一定的实用价值，能体现专业培养目标。"
        ),
        size_pt=12.0,
    )
    p2_3 = cell2.add_paragraph()
    p2_3.paragraph_format.first_line_indent = Pt(180)
    format_run(p2_3.add_run("指导教师签字："), size_pt=12.0)
    p2_4 = cell2.add_paragraph()
    p2_4.paragraph_format.first_line_indent = Pt(210)
    format_run(p2_4.add_run("2025年   月   日"), size_pt=12.0)

    cell3 = table.rows[3].cells[0]
    clear_cell_paragraphs(cell3)
    p3_1 = cell3.paragraphs[0]
    format_run(p3_1.add_run("4．开题评议组意见："), size_pt=12.0, bold=False)
    p3_2 = cell3.add_paragraph()
    p3_2.paragraph_format.first_line_indent = Pt(24)
    format_run(
        p3_2.add_run(
            "选题“基于改进RT-DETR的密集笼养异常禽只检测系统”符合专业培养目标，能够体现综合训练基本要求，具有一定的理论意义和实际价值，同意开题。"
        ),
        size_pt=12.0,
    )
    p3_3 = cell3.add_paragraph()
    p3_3.paragraph_format.first_line_indent = Pt(180)
    format_run(p3_3.add_run("组长（签字）："), size_pt=12.0)
    p3_4 = cell3.add_paragraph()
    p3_4.paragraph_format.first_line_indent = Pt(210)
    format_run(p3_4.add_run("2025年   月   日"), size_pt=12.0)

    doc.save(str(DOC_PATH))
    print(f"成功更新并保存: {DOC_PATH}")


if __name__ == "__main__":
    main()
