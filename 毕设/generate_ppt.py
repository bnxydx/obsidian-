"""
极简文字 + 清晰架构框图风格的 5 页本科毕业设计开题答辩 PPT
严格遵循《本科毕业设计开题要求》（含封面共 5 页、题目 <= 25 字、4 分 30 秒结构、含演讲备注）
去除 Emoji 与模板化套话，采用克制统一的学术蓝白配色与原生矢量结构框图。
输出文件：开题答辩PPT_MSF-DETR开题汇报.pptx
"""

from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE


WHITE = RGBColor(0xFF, 0xFF, 0xFF)
BG_LIGHT = RGBColor(0xF8, 0xFA, 0xFC)
BORDER_LIGHT = RGBColor(0xCB, 0xD5, 0xE1)

TECH_BLUE = RGBColor(0x16, 0x77, 0xFF)
DEEP_BLUE = RGBColor(0x1E, 0x3A, 0x8A)
SOFT_BLUE = RGBColor(0xEF, 0xF6, 0xFF)
SLATE_BG = RGBColor(0xF1, 0xF5, 0xF9)
ACCENT_ORANGE = RGBColor(0xD9, 0x77, 0x06)
ORANGE_BG = RGBColor(0xFF, 0xFB, 0xEB)

TEXT_DARK = RGBColor(0x0F, 0x17, 0x2A)
TEXT_MUTED = RGBColor(0x47, 0x55, 0x69)

FONT_NAME = "Microsoft YaHei"


def set_font(run, size=14, bold=False, color=TEXT_DARK):
    run.font.name = FONT_NAME
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def add_rect(slide, left, top, width, height, fill_color=WHITE, border_color=None, border_pt=1, rounded=True):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    s = slide.shapes.add_shape(shape_type, Inches(left), Inches(top), Inches(width), Inches(height))
    if rounded:
        s.adjustments[0] = 0.06
    s.fill.solid()
    s.fill.fore_color.rgb = fill_color
    if border_color:
        s.line.color.rgb = border_color
        s.line.width = Pt(border_pt)
    else:
        s.line.fill.background()
    return s


def add_box_text(slide, left, top, width, height, title, subtitle="", fill_color=WHITE, border_color=BORDER_LIGHT,
                 title_color=TEXT_DARK, sub_color=TEXT_MUTED, title_size=13, sub_size=11, align=PP_ALIGN.CENTER):
    box = add_rect(slide, left, top, width, height, fill_color=fill_color, border_color=border_color, border_pt=1.2)
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.10)
    tf.margin_right = Inches(0.10)
    tf.margin_top = Inches(0.05)
    tf.margin_bottom = Inches(0.05)
    p1 = tf.paragraphs[0]
    p1.alignment = align
    r1 = p1.add_run()
    r1.text = title
    set_font(r1, size=title_size, bold=True, color=title_color)
    if subtitle:
        p2 = tf.add_paragraph()
        p2.alignment = align
        r2 = p2.add_run()
        r2.text = subtitle
        set_font(r2, size=sub_size, bold=False, color=sub_color)
    return box


def add_num_badge(slide, left, top, size, num_text, bg_color=TECH_BLUE):
    badge = add_rect(slide, left, top, size, size, fill_color=bg_color)
    badge.adjustments[0] = 0.2
    tf = badge.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = num_text
    set_font(r, size=14, bold=True, color=WHITE)
    return badge


def add_arrow(slide, left, top, width, height, direction="down", color=TECH_BLUE):
    shape_map = {"down": MSO_SHAPE.DOWN_ARROW, "right": MSO_SHAPE.RIGHT_ARROW}
    arr = slide.shapes.add_shape(shape_map[direction], Inches(left), Inches(top), Inches(width), Inches(height))
    arr.fill.solid()
    arr.fill.fore_color.rgb = color
    arr.line.fill.background()
    return arr


def add_header(slide, num_str: str, title: str):
    add_rect(slide, 0, 0, 13.333, 7.5, fill_color=BG_LIGHT, rounded=False)
    add_rect(slide, 0, 0, 13.333, 0.88, fill_color=WHITE, border_color=BORDER_LIGHT, rounded=False)
    add_rect(slide, 0, 0.86, 13.333, 0.04, fill_color=TECH_BLUE, rounded=False)

    pill = add_rect(slide, 0.45, 0.17, 0.64, 0.52, fill_color=TECH_BLUE)
    pill.adjustments[0] = 0.18
    ptf = pill.text_frame
    ptf.vertical_anchor = MSO_ANCHOR.MIDDLE
    pp = ptf.paragraphs[0]
    pp.alignment = PP_ALIGN.CENTER
    pr = pp.add_run()
    pr.text = num_str
    set_font(pr, size=19, bold=True, color=WHITE)

    tb = slide.shapes.add_textbox(Inches(1.24), Inches(0.19), Inches(10.5), Inches(0.55))
    r1 = tb.text_frame.paragraphs[0].add_run()
    r1.text = title
    set_font(r1, size=22, bold=True, color=DEEP_BLUE)


def add_notes(slide, text: str):
    slide.notes_slide.notes_text_frame.text = text


def build_slide_1(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_rect(slide, 0, 0, 13.333, 7.5, fill_color=WHITE, rounded=False)
    add_rect(slide, 0, 0, 0.28, 7.5, fill_color=DEEP_BLUE, rounded=False)
    add_rect(slide, 0.28, 0, 0.08, 7.5, fill_color=TECH_BLUE, rounded=False)

    # 顶部学校标签
    tb_uni = slide.shapes.add_textbox(Inches(1.0), Inches(1.05), Inches(8.0), Inches(0.45))
    ru = tb_uni.text_frame.paragraphs[0].add_run()
    ru.text = "河北经贸大学 · 本科毕业设计开题答辩"
    set_font(ru, size=16, bold=True, color=TECH_BLUE)

    # 题目
    tb_title = slide.shapes.add_textbox(Inches(1.0), Inches(1.85), Inches(11.2), Inches(1.85))
    tf_t = tb_title.text_frame
    tf_t.word_wrap = True
    rt = tf_t.paragraphs[0].add_run()
    rt.text = "基于改进RT-DETR的密集笼养\n异常禽只检测系统"
    set_font(rt, size=40, bold=True, color=DEEP_BLUE)

    # 副标题
    tb_sub = slide.shapes.add_textbox(Inches(1.0), Inches(3.95), Inches(10.0), Inches(0.5))
    rs = tb_sub.text_frame.paragraphs[0].add_run()
    rs.text = "研究算法：MSF-DETR（Multi-Scale Fine-grained DETR）"
    set_font(rs, size=16, bold=False, color=TEXT_MUTED)

    # 分隔线
    add_rect(slide, 1.0, 4.75, 11.2, 0.03, fill_color=BORDER_LIGHT, rounded=False)

    # 个人信息
    tb_info = slide.shapes.add_textbox(Inches(1.0), Inches(5.10), Inches(10.5), Inches(1.5))
    itf = tb_info.text_frame
    itf.word_wrap = True
    for idx, txt in enumerate([
        "学院专业：管理科学与信息工程学院 · 人工智能",
        "汇 报 人：[请填写姓名]          学    号：[请填写学号]",
        "指导教师：[请填写指导教师]      汇报时间：2025年12月",
    ]):
        p = itf.paragraphs[0] if idx == 0 else itf.add_paragraph()
        p.space_after = Pt(10)
        r = p.add_run()
        r.text = txt
        set_font(r, size=15.5, bold=(idx == 0), color=TEXT_DARK if idx < 2 else TEXT_MUTED)

    add_notes(slide, "【第1页 封面（10秒）】各位老师好，我是人工智能专业的[姓名]，我的毕设题目是《基于改进RT-DETR的密集笼养异常禽只检测系统》，指导教师是[老师姓名]。")


def build_slide_2(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "01", "选题背景与核心任务")

    # 顶部课题说明（简洁直白）
    add_rect(slide, 0.45, 1.12, 12.43, 0.80, fill_color=SOFT_BLUE, border_color=TECH_BLUE, border_pt=1.2)
    tb_top = slide.shapes.add_textbox(Inches(0.70), Inches(1.28), Inches(11.9), Inches(0.48))
    p = tb_top.text_frame.paragraphs[0]
    r1 = p.add_run()
    r1.text = "研究目标："
    set_font(r1, size=15.5, bold=True, color=DEEP_BLUE)
    r2 = p.add_run()
    r2.text = "面向密集笼养鸡舍巡检场景，解决遮挡、小目标漏检及死禽与休眠活禽误报问题，实现异常禽只自动检测与告警。"
    set_font(r2, size=15, bold=False, color=TEXT_DARK)

    # 左栏：现场存在的问题
    tb_l = slide.shapes.add_textbox(Inches(0.45), Inches(2.12), Inches(5.8), Inches(0.40))
    rl = tb_l.text_frame.paragraphs[0].add_run()
    rl.text = "现场主要问题"
    set_font(rl, size=17, bold=True, color=DEEP_BLUE)

    pains = [
        ("01", "小目标漏检", "死禽被压覆后常仅露出局部羽毛或鸡爪（<32×32 px），深层下采样易丢失细节。"),
        ("02", "笼网与鸡群遮挡", "铁丝笼网反光产生伪边缘，鸡只密集堆叠，导致检测框断裂或漂移。"),
        ("03", "死禽与趴卧活禽混淆", "正常闭目休息的活禽与刚死亡禽只外观接近，普通分类头误报率较高。"),
    ]
    for i, (num, title, desc) in enumerate(pains):
        y = 2.62 + i * 1.48
        add_rect(slide, 0.45, y, 5.95, 1.30, fill_color=WHITE, border_color=BORDER_LIGHT)
        add_num_badge(slide, 0.68, y + 0.35, 0.56, num, bg_color=DEEP_BLUE)
        tb = slide.shapes.add_textbox(Inches(1.42), Inches(y + 0.22), Inches(4.78), Inches(0.90))
        tf = tb.text_frame
        tf.word_wrap = True
        pa = tf.paragraphs[0]
        pa.space_after = Pt(4)
        ra = pa.add_run()
        ra.text = title
        set_font(ra, size=15.5, bold=True, color=TEXT_DARK)
        pb = tf.add_paragraph()
        rb = pb.add_run()
        rb.text = desc
        set_font(rb, size=13, bold=False, color=TEXT_MUTED)

    # 右栏：本学期任务
    tb_r = slide.shapes.add_textbox(Inches(6.70), Inches(2.12), Inches(6.2), Inches(0.40))
    rr = tb_r.text_frame.paragraphs[0].add_run()
    rr.text = "本学期主要任务"
    set_font(rr, size=17, bold=True, color=DEEP_BLUE)

    tasks = [
        ("1", "整理公开数据", "下载公开禽类数据集并转为 COCO / YOLO 格式，补充小目标样本。"),
        ("2", "改进检测算法", "在 RT-DETRv2 中加入 P2 浅层融合、条状注意力与 SupCon 对比分支。"),
        ("3", "完成对比实验", "开展 4 组模块消融实验，并与 YOLOv11 进行同数据集横向对比。"),
        ("4", "系统部署集成", "剥离辅助分支导出 ONNX 模型，接入 Web 巡检系统实现检测与告警。"),
    ]
    for i, (num, title, desc) in enumerate(tasks):
        y = 2.62 + i * 1.11
        add_rect(slide, 6.70, y, 6.18, 0.96, fill_color=WHITE, border_color=BORDER_LIGHT)
        add_num_badge(slide, 6.88, y + 0.22, 0.50, num, bg_color=TECH_BLUE)
        tb = slide.shapes.add_textbox(Inches(7.54), Inches(y + 0.16), Inches(5.18), Inches(0.68))
        tf = tb.text_frame
        tf.word_wrap = True
        pa = tf.paragraphs[0]
        ra = pa.add_run()
        ra.text = f"{title}："
        set_font(ra, size=14.5, bold=True, color=TECH_BLUE)
        rb = pa.add_run()
        rb.text = desc
        set_font(rb, size=13, bold=False, color=TEXT_DARK)

    add_notes(slide, "【第2页 选题与任务（40秒）】针对密集笼养鸡舍的小目标漏检、笼网遮挡和死禽活禽外观混淆问题，本学期主要完成公开数据整理、RT-DETRv2 算法改进、消融对比实验与 ONNX 系统部署四项任务。")


def build_slide_3(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "02", "技术路线与模型结构")

    # 左侧：纯框图结构（极少文字，突出结构与模块分工）
    add_rect(slide, 0.45, 1.06, 8.25, 6.16, fill_color=WHITE, border_color=BORDER_LIGHT)
    tb_l = slide.shapes.add_textbox(Inches(0.65), Inches(1.14), Inches(7.8), Inches(0.36))
    rl = tb_l.text_frame.paragraphs[0].add_run()
    rl.text = "MSF-DETR 结构与技术路线图（灰框：开源复用  |  蓝/橙框：本人设计）"
    set_font(rl, size=13, bold=True, color=DEEP_BLUE)

    # 输入 -> Backbone -> C2..C5
    add_box_text(slide, 2.55, 1.56, 4.05, 0.46, "输入图像 [B, 3, 640, 640]  (公开数据集)", "",
                 fill_color=SLATE_BG, border_color=TEXT_MUTED, title_color=TEXT_DARK, title_size=12)
    add_arrow(slide, 4.45, 2.04, 0.24, 0.15, "down", TEXT_MUTED)

    add_box_text(slide, 2.55, 2.21, 4.05, 0.46, "Backbone 主干网络 (RT-DETRv2 / ResNet)", "",
                 fill_color=SLATE_BG, border_color=TEXT_MUTED, title_color=TEXT_DARK, title_size=12)
    add_arrow(slide, 4.45, 2.69, 0.24, 0.15, "down", TEXT_MUTED)

    scales = [("C2 (1/4)", TECH_BLUE, SOFT_BLUE), ("C3 (1/8)", TECH_BLUE, SOFT_BLUE), ("C4 (1/16)", TEXT_MUTED, SLATE_BG), ("C5 (1/32)", TEXT_MUTED, SLATE_BG)]
    for i, (sc_t, bd_c, bg_c) in enumerate(scales):
        add_box_text(slide, 0.85 + i * 1.85, 2.86, 1.65, 0.40, sc_t, "", fill_color=bg_c, border_color=bd_c, title_color=bd_c, title_size=11.5)

    add_arrow(slide, 2.48, 3.28, 0.22, 0.16, "down", TECH_BLUE)
    add_arrow(slide, 6.18, 3.28, 0.22, 0.16, "down", TECH_BLUE)

    # 两大改进模块
    add_box_text(slide, 0.72, 3.46, 3.65, 0.78, "P2 浅层特征融合", "C2+C3 融合，保留小目标细节",
                 fill_color=SOFT_BLUE, border_color=TECH_BLUE, title_color=DEEP_BLUE, sub_color=TECH_BLUE, title_size=13, sub_size=11)
    add_box_text(slide, 4.72, 3.46, 3.75, 0.78, "轻量化多尺度注意力", "通道 + 条状空间注意力抗笼网干扰",
                 fill_color=SOFT_BLUE, border_color=TECH_BLUE, title_color=DEEP_BLUE, sub_color=TECH_BLUE, title_size=13, sub_size=11)

    add_arrow(slide, 4.45, 4.26, 0.24, 0.15, "down", TECH_BLUE)

    # Transformer 编解码
    add_box_text(slide, 1.95, 4.43, 5.25, 0.50, "Transformer 编解码器 (AIFI + Decoder)", "",
                 fill_color=SLATE_BG, border_color=TEXT_MUTED, title_color=TEXT_DARK, title_size=12.5)

    # 双分支分叉
    add_arrow(slide, 2.40, 4.95, 0.22, 0.16, "down", DEEP_BLUE)
    add_arrow(slide, 6.45, 4.95, 0.22, 0.16, "down", ACCENT_ORANGE)

    add_box_text(slide, 0.72, 5.14, 3.65, 0.76, "检测预测头 (Box + Cls)", "GIoU + L1 + Focal Loss",
                 fill_color=SOFT_BLUE, border_color=DEEP_BLUE, title_color=DEEP_BLUE, sub_color=TEXT_MUTED, title_size=12.5, sub_size=11)
    add_box_text(slide, 4.72, 5.14, 3.75, 0.76, "SupCon 对比投影头", "仅训练期计算对比损失",
                 fill_color=ORANGE_BG, border_color=ACCENT_ORANGE, title_color=ACCENT_ORANGE, sub_color=TEXT_MUTED, title_size=12.5, sub_size=11)

    add_arrow(slide, 2.40, 5.92, 0.22, 0.15, "down", DEEP_BLUE)
    add_arrow(slide, 6.45, 5.92, 0.22, 0.15, "down", ACCENT_ORANGE)

    add_box_text(slide, 0.72, 6.09, 3.65, 0.56, "导出 ONNX → 输出异常框与告警", "",
                 fill_color=DEEP_BLUE, border_color=DEEP_BLUE, title_color=WHITE, title_size=12.5)
    add_box_text(slide, 4.72, 6.09, 3.75, 0.56, "推理期直接剪枝移除 (不增耗时)", "",
                 fill_color=ACCENT_ORANGE, border_color=ACCENT_ORANGE, title_color=WHITE, title_size=12.5)

    # 右侧：真实数据图 + 4 个简洁试跑数字
    add_rect(slide, 8.90, 1.06, 3.98, 2.75, fill_color=WHITE, border_color=BORDER_LIGHT)
    tb_img = slide.shapes.add_textbox(Inches(9.08), Inches(1.14), Inches(3.6), Inches(0.32))
    ri = tb_img.text_frame.paragraphs[0].add_run()
    ri.text = "公开数据集样例"
    set_font(ri, size=13.5, bold=True, color=DEEP_BLUE)

    sample_img = Path(r"C:\D\obsidian笔记\毕设\msf_detr\datasets\chicken_public\val\images\usa_3-8915-_jpg.rf.fcbefbc4b7d8c539b95a88fafd2fecb1.jpg")
    if sample_img.exists():
        slide.shapes.add_picture(str(sample_img), Inches(9.08), Inches(1.50), width=Inches(3.62), height=Inches(2.15))

    tb_kpi = slide.shapes.add_textbox(Inches(8.90), Inches(3.96), Inches(3.98), Inches(0.35))
    rk = tb_kpi.text_frame.paragraphs[0].add_run()
    rk.text = "小规模试跑验证结果"
    set_font(rk, size=14.5, bold=True, color=DEEP_BLUE)

    kpis = [
        ("100 组", "10,784 框 (COCO+YOLO)", TECH_BLUE),
        ("Loss 收敛", "1-Epoch 端到端跑通", DEEP_BLUE),
        ("-98,688", "推理期剥离投影头参数", ACCENT_ORANGE),
        ("28.7 FPS", "ONNX (80.7MB) CPU 实测", TECH_BLUE),
    ]
    for i, (val, lbl, col) in enumerate(kpis):
        col_i = i % 2
        row_i = i // 2
        kx = 8.90 + col_i * 2.04
        ky = 4.40 + row_i * 1.42
        add_box_text(slide, kx, ky, 1.94, 1.28, val, lbl, fill_color=WHITE, border_color=col,
                     title_color=col, sub_color=TEXT_MUTED, title_size=19, sub_size=11)

    add_notes(slide, "【第3页 技术路线与模型结构（3分钟）】左侧展示了输入到输出的完整结构：复用开源骨干提取多尺度特征后，本人设计了 P2 浅层融合、轻量化多尺度注意力以及训练期 SupCon 对比投影头，推理时直接剪枝移除投影头并导出 ONNX。右侧是已下载的 100 组公开数据与 1-Epoch 试跑及 ONNX 导出实测结果。")


def build_slide_4(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "03", "研究进度安排")

    add_rect(slide, 0.45, 1.15, 12.43, 0.65, fill_color=ORANGE_BG, border_color=ACCENT_ORANGE, border_pt=1.2)
    tb_m = slide.shapes.add_textbox(Inches(0.70), Inches(1.28), Inches(11.9), Inches(0.40))
    rm = tb_m.text_frame.paragraphs[0].add_run()
    rm.text = "关键节点：2026年2月中旬做出第一个可运行完整版   |   2026年2月下旬开始全面测试"
    set_font(rm, size=15.5, bold=True, color=ACCENT_ORANGE)

    phases = [
        ("阶段一 · 数据与环境", "2025.11 - 2025.12", "• 扩充公开数据集并转格式\n• 配置 RTX 5060 Ti 环境\n• 跑通 RT-DETRv2 基线", "成果：数据集 + 基线日志", DEEP_BLUE),
        ("阶段二 · 核心功能实现", "2026.01 - 2026.02", "• 训练三大改进模块\n• 2月中旬出首个可运行版\n• 编写系统推理检测接口", "成果：算法源码 + 权重", TECH_BLUE),
        ("阶段三 · 测试与修改", "2026.02 - 2026.03", "• 2月下旬开始全面测试\n• 4组消融 + YOLOv11对比\n• 导出 ONNX 并联调系统", "成果：评测表 + 系统原型", TECH_BLUE),
        ("阶段四 · 论文撰写", "2026.04 - 2026.05", "• 绘制热力图与聚类图\n• 撰写并修改毕业论文\n• 整理测试记录与答辩", "成果：论文定稿 + 答辩", DEEP_BLUE),
    ]

    for i, (title, tm, desc, chk, col) in enumerate(phases):
        x = 0.45 + i * 3.22
        add_rect(slide, x, 2.15, 2.82, 4.70, fill_color=WHITE, border_color=BORDER_LIGHT)
        add_box_text(slide, x, 2.15, 2.82, 0.90, title, tm, fill_color=col, border_color=col, title_color=WHITE, sub_color=WHITE, title_size=15, sub_size=12.5)

        tb_b = slide.shapes.add_textbox(Inches(x + 0.18), Inches(3.32), Inches(2.46), Inches(2.20))
        btf = tb_b.text_frame
        btf.word_wrap = True
        rb = btf.paragraphs[0].add_run()
        rb.text = desc
        set_font(rb, size=13.5, bold=False, color=TEXT_DARK)

        add_box_text(slide, x + 0.16, 5.80, 2.50, 0.82, chk, "", fill_color=BG_LIGHT, border_color=col, title_color=col, title_size=12.5)

        if i < len(phases) - 1:
            add_arrow(slide, x + 2.88, 4.28, 0.28, 0.34, "right", col)

    add_notes(slide, "【第4页 进度安排（25秒）】12月底完成数据与基线；明年2月中旬做出首个可运行完整版；2月下旬开始消融对比测试与系统联调；4-5月完成论文与答辩。")


def build_slide_5(prs: Presentation):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_header(slide, "04", "预期成果与检验方式")

    deliverables = [
        ("01", "算法源代码与模型权重", "MSF-DETR PyTorch 源码、最优 .pth 权重及剪枝后的 ONNX 模型", DEEP_BLUE),
        ("02", "标准化公开数据集", "COCO / YOLO 双格式公开禽类数据集及小目标增强脚本", TECH_BLUE),
        ("03", "可运行检测系统原型", "支持图片/视频流推理、死禽红框告警与检测记录保存", TECH_BLUE),
        ("04", "毕业论文与测试记录", "包含消融实验数据、YOLOv11 对比表及可视化分析报告", DEEP_BLUE),
    ]
    for i, (num, title, desc, col) in enumerate(deliverables):
        col_i = i % 2
        row_i = i // 2
        x = 0.45 + col_i * 6.32
        y = 1.25 + row_i * 1.80
        add_rect(slide, x, y, 6.10, 1.54, fill_color=WHITE, border_color=BORDER_LIGHT)
        add_num_badge(slide, x + 0.28, y + 0.42, 0.68, num, bg_color=col)
        tb = slide.shapes.add_textbox(Inches(x + 1.18), Inches(y + 0.34), Inches(4.70), Inches(0.95))
        tf = tb.text_frame
        tf.word_wrap = True
        p1 = tf.paragraphs[0]
        p1.space_after = Pt(6)
        r1 = p1.add_run()
        r1.text = title
        set_font(r1, size=16.5, bold=True, color=DEEP_BLUE)
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = desc
        set_font(r2, size=13.5, bold=False, color=TEXT_DARK)

    # 底部检验流程
    add_rect(slide, 0.45, 5.08, 12.43, 1.90, fill_color=SOFT_BLUE, border_color=TECH_BLUE, border_pt=1.2)
    tb_v = slide.shapes.add_textbox(Inches(0.70), Inches(5.22), Inches(11.8), Inches(0.38))
    vr = tb_v.text_frame.paragraphs[0].add_run()
    vr.text = "功能检验方案"
    set_font(vr, size=16, bold=True, color=DEEP_BLUE)

    add_box_text(slide, 0.70, 5.74, 3.55, 0.98, "检验测试样例", "密集遮挡死禽与休眠活禽验证集/视频流", fill_color=WHITE, border_color=TECH_BLUE, title_color=DEEP_BLUE, sub_color=TEXT_MUTED, title_size=14, sub_size=11.5)
    add_arrow(slide, 4.38, 6.07, 0.38, 0.32, "right", TECH_BLUE)
    add_box_text(slide, 4.88, 5.74, 3.55, 0.98, "检测精度检验", "小目标 Recall_S 提升 & 误报率下降", fill_color=WHITE, border_color=TECH_BLUE, title_color=DEEP_BLUE, sub_color=TEXT_MUTED, title_size=14, sub_size=11.5)
    add_arrow(slide, 8.56, 6.07, 0.38, 0.32, "right", TECH_BLUE)
    add_box_text(slide, 9.06, 5.74, 3.55, 0.98, "系统运行检验", "ONNX 实时推理帧率 & 告警记录稳定性", fill_color=WHITE, border_color=DEEP_BLUE, title_color=DEEP_BLUE, sub_color=TEXT_MUTED, title_size=14, sub_size=11.5)

    add_notes(slide, "【第5页 预期成果（15秒）】期末交付源码与 ONNX 模型、公开数据集、检测系统原型及论文与测试记录；届时通过密集遮挡与休眠活禽验证集和视频流现场检验召回率、误报率与实时帧率。")


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    build_slide_1(prs)
    build_slide_2(prs)
    build_slide_3(prs)
    build_slide_4(prs)
    build_slide_5(prs)

    out_path = Path(r"C:\D\obsidian笔记\毕设\开题答辩PPT_MSF-DETR开题汇报.pptx")
    prs.save(str(out_path))
    print(f"PPT 生成成功: {out_path} ({out_path.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
