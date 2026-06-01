# -*- coding: utf-8 -*-
"""
Build the executive presentation for LLM Inference Cost & Optimization research.
Clean, business-style 16:9 deck with consistent layout.
"""
import os
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.oxml.ns import qn
from copy import deepcopy
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
CHART_DIR = os.path.join(HERE, "charts")

# ------------- Design tokens -------------
COLOR = {
    "primary":   RGBColor(0x1F, 0x4E, 0x79),
    "accent":    RGBColor(0x2E, 0x86, 0xAB),
    "highlight": RGBColor(0xE8, 0x83, 0x3A),
    "success":   RGBColor(0x4C, 0xAF, 0x50),
    "muted":     RGBColor(0x8F, 0xA3, 0xB5),
    "dark":      RGBColor(0x1F, 0x2A, 0x37),
    "lightbg":   RGBColor(0xF6, 0xF8, 0xFA),
    "white":     RGBColor(0xFF, 0xFF, 0xFF),
    "softblue":  RGBColor(0xE8, 0xF0, 0xF7),
    "softoran":  RGBColor(0xFD, 0xEA, 0xD9),
}
FONT = "PingFang SC"
FONT_EN = "Calibri"


# ------------- Presentation setup -------------
prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]


# ------------- Helpers -------------
def add_rect(slide, x, y, w, h, fill, line=None):
    shp = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, y, w, h)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
    shp.shadow.inherit = False
    return shp


def add_text(slide, x, y, w, h, text, *, size=14, bold=False, color=None,
             align=PP_ALIGN.LEFT, font=None, anchor=MSO_ANCHOR.TOP, line_spacing=1.15):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.margin_left = tf.margin_right = Emu(0)
    tf.margin_top = tf.margin_bottom = Emu(0)
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    lines = text.split("\n") if isinstance(text, str) else text
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = line_spacing
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.name = font or FONT
        if color is not None:
            r.font.color.rgb = color
    return tb


def add_page_header(slide, kicker, title, page_no=None, total=None):
    # top bar
    add_rect(slide, Emu(0), Emu(0), SW, Inches(0.08), COLOR["primary"])
    # accent strip
    add_rect(slide, Emu(0), Inches(0.08), Inches(0.6), Inches(0.06), COLOR["highlight"])
    # kicker
    add_text(slide, Inches(0.6), Inches(0.22), Inches(10), Inches(0.35),
             kicker, size=12, bold=True, color=COLOR["highlight"])
    # title
    add_text(slide, Inches(0.6), Inches(0.55), Inches(11), Inches(0.7),
             title, size=26, bold=True, color=COLOR["primary"])
    # divider
    add_rect(slide, Inches(0.6), Inches(1.25), Inches(12.1), Emu(9000), COLOR["muted"])
    # page number
    if page_no is not None:
        add_text(slide, Inches(11.5), Inches(0.22), Inches(1.3), Inches(0.35),
                 f"{page_no:02d} / {total:02d}", size=10, color=COLOR["muted"],
                 align=PP_ALIGN.RIGHT)


def add_footer(slide, source=None):
    add_rect(slide, Emu(0), SH - Inches(0.35), SW, Inches(0.35), COLOR["lightbg"])
    add_text(slide, Inches(0.6), SH - Inches(0.32), Inches(8), Inches(0.3),
             "LLM 推理性能 × 成本 × Infra 研究 · 面向 CPEI 指标",
             size=9, color=COLOR["muted"])
    if source:
        add_text(slide, Inches(8.5), SH - Inches(0.32), Inches(4.5), Inches(0.3),
                 f"来源：{source}", size=9, color=COLOR["muted"], align=PP_ALIGN.RIGHT)


def add_image(slide, path, x, y, w, h):
    pic = slide.shapes.add_picture(path, x, y, width=w, height=h)
    return pic


TOTAL_PAGES = 15


# =============================================================
# Slide 1 — Cover
# =============================================================
s = prs.slides.add_slide(BLANK)
# full background
add_rect(s, Emu(0), Emu(0), SW, SH, COLOR["primary"])
# decorative bars
add_rect(s, Inches(0.6), Inches(1.2), Inches(0.15), Inches(3), COLOR["highlight"])
add_rect(s, Inches(0.6), Inches(4.4), Inches(4), Emu(12000), COLOR["highlight"])

# eyebrow
add_text(s, Inches(0.85), Inches(1.2), Inches(10), Inches(0.5),
         "INFERENCE OPTIMIZATION · COST ECONOMICS · CPEI",
         size=13, bold=True, color=COLOR["highlight"], font=FONT_EN)
# title
add_text(s, Inches(0.85), Inches(1.8), Inches(12), Inches(1.4),
         "大模型推理性能 × 成本 × AI Infra",
         size=44, bold=True, color=COLOR["white"])
add_text(s, Inches(0.85), Inches(3.0), Inches(12), Inches(1.2),
         "构建统一的推理优化评价指标 — CPEI",
         size=28, color=COLOR["softblue"])

# subtitle / abstract
add_text(s, Inches(0.85), Inches(4.7), Inches(11.5), Inches(1.8),
         "从硬件 TCO、能耗与 GPU 利用率切入，\n"
         "量化推理性能提升如何传导到 $/Mtoken，\n"
         "并沉淀一个可跨团队、跨硬件、跨方案对比的效率指标。",
         size=18, color=COLOR["white"], line_spacing=1.35)

# footer strip
add_rect(s, Emu(0), SH - Inches(0.55), SW, Inches(0.55), COLOR["dark"])
add_text(s, Inches(0.85), SH - Inches(0.48), Inches(6), Inches(0.4),
         "推理优化研究组   ·   2026-05-13   ·   v1.0",
         size=12, color=COLOR["white"])
add_text(s, Inches(7), SH - Inches(0.48), Inches(5.8), Inches(0.4),
         "Claude Opus 4.7 · 内部研究汇报",
         size=11, color=COLOR["muted"], align=PP_ALIGN.RIGHT)


# =============================================================
# Slide 2 — Executive Summary
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "EXECUTIVE SUMMARY", "一句话：推理成本正以每年 10× 下降，CPEI 告诉你谁在推动它", 2, TOTAL_PAGES)

# 4 hero stats
def hero_card(x, y, w, h, big, small, sub, color):
    add_rect(s, x, y, w, h, COLOR["white"], line=COLOR["muted"])
    add_rect(s, x, y, Inches(0.08), h, color)
    add_text(s, x + Inches(0.25), y + Inches(0.2), w - Inches(0.3), Inches(0.9),
             big, size=34, bold=True, color=color)
    add_text(s, x + Inches(0.25), y + Inches(1.1), w - Inches(0.3), Inches(0.35),
             small, size=12, bold=True, color=COLOR["dark"])
    add_text(s, x + Inches(0.25), y + Inches(1.45), w - Inches(0.3), Inches(0.9),
             sub, size=10, color=COLOR["muted"], line_spacing=1.3)

cardw, cardh = Inches(3.0), Inches(2.2)
gap = Inches(0.13)
x0 = Inches(0.6)
y0 = Inches(1.55)
hero_card(x0,                    y0, cardw, cardh, "10×", "$/Mtoken 年降速率",
          "Epoch AI / MIT 数据：同等质量下每 2 个月减半，\n算法 + 硬件 + 系统三力叠加。", COLOR["primary"])
hero_card(x0 + (cardw+gap)*1,    y0, cardw, cardh, "55-80%", "企业 GPU 支出流向推理",
          "训练一次、推理一生。上线后每小时都在烧钱，\nOPEX 长尾压倒 CAPEX。", COLOR["highlight"])
hero_card(x0 + (cardw+gap)*2,    y0, cardw, cardh, "5-15%", "推理场景的 MFU",
          "内存带宽束缚导致大量算力闲置，\n优化空间主要在 MBU / 批处理 / 分离架构。", COLOR["accent"])
hero_card(x0 + (cardw+gap)*3,    y0, cardw, cardh, "24×", "vLLM vs HF 吞吐增益",
          "PagedAttention + Continuous Batching\n单项优化就能改写经济学。", COLOR["success"])

# Key takeaway bar
add_rect(s, Inches(0.6), Inches(4.05), Inches(12.1), Inches(2.7), COLOR["softblue"])
add_text(s, Inches(0.85), Inches(4.18), Inches(11.8), Inches(0.5),
         "核心命题  ·  推理性能提升 → 推理成本下降的传导链",
         size=16, bold=True, color=COLOR["primary"])

arrow_y = Inches(4.95)
steps = ["硬件/算法/系统优化", "Throughput ↑ & Goodput ↑", "单 GPU 摊销更多 token",
         "能耗/token ↓", "$/Mtoken ↓  |  CPEI ↑"]
step_w = Inches(2.25)
step_gap = Inches(0.15)
total_w = step_w * 5 + step_gap * 4
x_cur = Inches(0.6) + (Inches(12.1) - total_w) / 2
for i, txt in enumerate(steps):
    fill = COLOR["primary"] if i == len(steps) - 1 else COLOR["white"]
    text_color = COLOR["white"] if i == len(steps) - 1 else COLOR["primary"]
    box = add_rect(s, x_cur, arrow_y, step_w, Inches(0.9), fill, line=COLOR["primary"])
    add_text(s, x_cur, arrow_y, step_w, Inches(0.9), txt,
             size=11, bold=True, color=text_color,
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    if i < len(steps) - 1:
        arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW,
                                 x_cur + step_w, arrow_y + Inches(0.3),
                                 step_gap, Inches(0.3))
        arr.fill.solid()
        arr.fill.fore_color.rgb = COLOR["highlight"]
        arr.line.fill.background()
    x_cur += step_w + step_gap

add_text(s, Inches(0.85), Inches(6.05), Inches(11.8), Inches(0.6),
         "提案：用 CPEI = (Goodput × 质量) / ($/Mtoken × 归一化能耗) 统一评价推理优化效果。",
         size=13, bold=True, color=COLOR["dark"])
add_footer(s, "Spheron 2026 / Epoch AI / Introl 2025（已改写以合规）")


# =============================================================
# Slide 3 — Cost decline trend
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "趋势", "LLMflation：同等质量下 $/Mtoken 3 年缩水 50 倍", 3, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "01_cost_decline.png"),
          Inches(0.6), Inches(1.45), Inches(7.8), Inches(4.9))

add_rect(s, Inches(8.7), Inches(1.45), Inches(4.1), Inches(4.9), COLOR["lightbg"])
add_text(s, Inches(8.9), Inches(1.55), Inches(3.8), Inches(0.4),
         "年降速率 10× 的三大驱动", size=14, bold=True, color=COLOR["primary"])
drivers = [
    ("硬件", "H100→B200，FP8→FP4，\nHBM3→HBM3e 带宽 3.35→8 TB/s"),
    ("算法", "MoE、蒸馏、剪枝、\n投机解码 2–3× 加速"),
    ("系统", "vLLM / SGLang / TRT-LLM\n单栈 2–24× 吞吐提升"),
]
yy = Inches(2.05)
for tag, body in drivers:
    add_rect(s, Inches(8.9), yy, Inches(0.8), Inches(1.15), COLOR["primary"])
    add_text(s, Inches(8.9), yy, Inches(0.8), Inches(1.15),
             tag, size=13, bold=True, color=COLOR["white"],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, Inches(9.8), yy + Inches(0.1), Inches(2.9), Inches(1.0),
             body, size=11, color=COLOR["dark"], line_spacing=1.3)
    yy += Inches(1.30)

add_text(s, Inches(8.9), Inches(6.0), Inches(3.8), Inches(0.4),
         "→ 三力乘法叠加 ≈ 10×/年", size=12, bold=True, color=COLOR["highlight"])

add_footer(s, "Epoch AI 2026 · Introl 2025 · arXiv 2511.23455")


# =============================================================
# Slide 4 — TCO breakdown
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "成本结构", "推理 TCO 拆解：硬件折旧主导，电费是第二大项", 4, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "02_tco_breakdown.png"),
          Inches(0.6), Inches(1.45), Inches(7.2), Inches(4.9))

# side insights
xi = Inches(8.1)
insights = [
    ("55%", "硬件折旧占比过半",
     "$300K–$400K 整机 / 3 年折旧，所以提高利用率 = 摊薄这 55%。"),
    ("15-25%", "电费 + 冷却在 OPEX 占比",
     "美国工业电价 2025 年均 $0.086/kWh，极端地区可达 $0.25/kWh。"),
    ("×1.67", "PUE 差异的放大系数",
     "同套硬件放在 PUE 1.08 vs 1.8 的机房，电费相差 67%。"),
]
yy = Inches(1.5)
for big, title, body in insights:
    add_rect(s, xi, yy, Inches(4.7), Inches(1.55), COLOR["white"], line=COLOR["muted"])
    add_rect(s, xi, yy, Inches(0.08), Inches(1.55), COLOR["highlight"])
    add_text(s, xi + Inches(0.2), yy + Inches(0.1), Inches(1.3), Inches(0.7),
             big, size=24, bold=True, color=COLOR["highlight"])
    add_text(s, xi + Inches(1.6), yy + Inches(0.15), Inches(3), Inches(0.4),
             title, size=13, bold=True, color=COLOR["primary"])
    add_text(s, xi + Inches(1.6), yy + Inches(0.55), Inches(3), Inches(1.0),
             body, size=10, color=COLOR["dark"], line_spacing=1.3)
    yy += Inches(1.65)

add_footer(s, "Spheron Network · Thunder Said Energy · Statista 2025")


# =============================================================
# Slide 5 — Metrics system
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "指标体系", "推理性能：六个核心指标，两层关注人（用户 vs 系统）", 5, TOTAL_PAGES)

# User-facing
add_rect(s, Inches(0.6), Inches(1.55), Inches(6.0), Inches(4.8), COLOR["softblue"])
add_text(s, Inches(0.85), Inches(1.7), Inches(5.5), Inches(0.45),
         "① 用户感知层", size=16, bold=True, color=COLOR["primary"])

user_metrics = [
    ("TTFT", "Time To First Token", "对话流畅度的第一印象\n目标：< 500ms（交互场景）"),
    ("TPOT / ITL", "Time Per Output Token", "流式生成的逐字速度\n目标：< 50ms / token"),
    ("E2E Latency", "End-to-End Latency", "总耗时，完成一次任务\n批任务场景主导指标"),
]
yy = Inches(2.3)
for k, en, body in user_metrics:
    add_text(s, Inches(0.85), yy, Inches(2.2), Inches(0.4), k,
             size=14, bold=True, color=COLOR["primary"])
    add_text(s, Inches(0.85), yy + Inches(0.35), Inches(2.2), Inches(0.3),
             en, size=9, color=COLOR["muted"], font=FONT_EN)
    add_text(s, Inches(3.1), yy, Inches(3.4), Inches(1.1), body,
             size=11, color=COLOR["dark"], line_spacing=1.3)
    yy += Inches(1.3)

# System-facing
add_rect(s, Inches(6.9), Inches(1.55), Inches(5.85), Inches(4.8), COLOR["softoran"])
add_text(s, Inches(7.15), Inches(1.7), Inches(5.5), Inches(0.45),
         "② 系统与经济层", size=16, bold=True, color=COLOR["highlight"])

sys_metrics = [
    ("Throughput", "tokens/s, req/s", "系统原始吞吐能力\n容易被吞吐优化带偏"),
    ("Goodput", "满足 SLO 的有效吞吐", "真正的商业价值\nDistServe 证明的北极星"),
    ("MFU / MBU", "FLOPs / 带宽利用率", "硬件榨取度\n推理典型 MFU 仅 5–15%"),
]
yy = Inches(2.3)
for k, en, body in sys_metrics:
    add_text(s, Inches(7.15), yy, Inches(2.2), Inches(0.4), k,
             size=14, bold=True, color=COLOR["highlight"])
    add_text(s, Inches(7.15), yy + Inches(0.35), Inches(2.2), Inches(0.3),
             en, size=9, color=COLOR["muted"], font=FONT_EN)
    add_text(s, Inches(9.4), yy, Inches(3.35), Inches(1.1), body,
             size=11, color=COLOR["dark"], line_spacing=1.3)
    yy += Inches(1.3)

add_text(s, Inches(0.6), Inches(6.45), Inches(12.1), Inches(0.4),
         "⚠  只看 Throughput 会在高并发下导致 SLO 违约；Goodput 才是真实收益。",
         size=11, bold=True, color=COLOR["highlight"])

add_footer(s, "NVIDIA 2025 · TutorialQ 2026 · DistServe arXiv 2401.09670")


# =============================================================
# Slide 6 — Roofline
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "Infra 本质", "Roofline 模型：推理为何是内存带宽问题，而不是算力问题", 6, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "03_roofline.png"),
          Inches(0.6), Inches(1.45), Inches(7.8), Inches(4.9))

# right panel
xi = Inches(8.7)
add_rect(s, xi, Inches(1.45), Inches(4.05), Inches(4.9), COLOR["lightbg"])
add_text(s, xi + Inches(0.2), Inches(1.55), Inches(3.7), Inches(0.4),
         "为什么这决定了成本？", size=14, bold=True, color=COLOR["primary"])
bullets = [
    "H100 拐点 ≈ 295 FLOPs/Byte，\n而 decode batch=1 只有 AI ≈ 1",
    "绝大多数 FLOPs 闲置，GPU 大部分\n时间在等 HBM 搬权重",
    "提高 batch → 提高 AI → 提高 MFU，\n但会牺牲 TTFT",
    "量化 / KV-cache 压缩直接减少\n需要搬运的字节 → 吞吐线性上升",
]
yy = Inches(2.05)
for b in bullets:
    add_rect(s, xi + Inches(0.2), yy + Inches(0.12), Inches(0.12), Inches(0.12), COLOR["highlight"])
    add_text(s, xi + Inches(0.45), yy, Inches(3.4), Inches(0.95), b,
             size=11, color=COLOR["dark"], line_spacing=1.35)
    yy += Inches(1.0)

add_footer(s, "Williams et al. 2009 · JAX Scaling Book · Spheron 2026")


# =============================================================
# Slide 7 — Optimization stack
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "优化杠杆", "累计优化效应：吞吐 40×，$/Mtoken 下降 95%", 7, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "04_opt_stack.png"),
          Inches(0.6), Inches(1.45), Inches(12.1), Inches(4.5))

# bottom takeaway
add_rect(s, Inches(0.6), Inches(6.05), Inches(12.1), Inches(1.05), COLOR["softblue"])
add_text(s, Inches(0.85), Inches(6.15), Inches(11.8), Inches(0.4),
         "关键洞察", size=12, bold=True, color=COLOR["primary"])
add_text(s, Inches(0.85), Inches(6.5), Inches(11.8), Inches(0.55),
         "相邻两级优化的叠加效应 ≈ 乘法，不是加法。Baseline→B200+FP4 的 40× 吞吐来自"
         "五层优化各贡献 1.7–3× 的复利。",
         size=11, color=COLOR["dark"], line_spacing=1.4)

add_footer(s, "vLLM SOSP 2023 · NVIDIA 2025 · Codersera 2026")


# =============================================================
# Slide 8 — Engines
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "系统层", "推理引擎：选择决定了起点", 8, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "06_engines.png"),
          Inches(0.6), Inches(1.45), Inches(8.0), Inches(4.2))

# right matrix
xi = Inches(8.9)
add_text(s, xi, Inches(1.5), Inches(3.8), Inches(0.4),
         "选型速览", size=14, bold=True, color=COLOR["primary"])
rows = [
    ("vLLM", "生产默认，生态最大", COLOR["accent"]),
    ("SGLang", "前缀共享场景 6× 领先", COLOR["highlight"]),
    ("TensorRT-LLM", "单模型上线绝对性能", COLOR["primary"]),
    ("TGI", "HuggingFace 生态衔接", COLOR["muted"]),
]
yy = Inches(2.0)
for name, desc, c in rows:
    add_rect(s, xi, yy, Inches(3.8), Inches(0.85), COLOR["white"], line=COLOR["muted"])
    add_rect(s, xi, yy, Inches(0.1), Inches(0.85), c)
    add_text(s, xi + Inches(0.2), yy + Inches(0.08), Inches(3.5), Inches(0.4),
             name, size=12, bold=True, color=c)
    add_text(s, xi + Inches(0.2), yy + Inches(0.45), Inches(3.5), Inches(0.35),
             desc, size=10, color=COLOR["dark"])
    yy += Inches(0.95)

# bottom note
add_text(s, Inches(0.6), Inches(5.8), Inches(12.1), Inches(0.8),
         "注：不同工作负载（长上下文、RAG、多轮对话、结构化输出）会改变排名。\n"
         "PagedAttention + Continuous Batching 的组合已经是开源社区的事实标准。",
         size=11, color=COLOR["dark"], line_spacing=1.4)

add_footer(s, "LMSYS 2024 · Prem AI 2026 · Particula 2026")


# =============================================================
# Slide 9 — Quantization
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "算法层", "量化：最划算的单项优化", 9, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "07_quant.png"),
          Inches(0.6), Inches(1.45), Inches(8.0), Inches(4.3))

xi = Inches(8.9)
add_text(s, xi, Inches(1.55), Inches(3.9), Inches(0.4),
         "Red Hat / Neural Magic 50万次评测", size=13, bold=True, color=COLOR["primary"])
add_text(s, xi, Inches(2.0), Inches(3.9), Inches(0.35),
         "arXiv 2411.02355（2024）", size=9, color=COLOR["muted"], font=FONT_EN)

conclusions = [
    ("FP8", "近乎无损", "对全尺寸模型质量几乎无影响"),
    ("INT8", "1–3% 降级", "多数业务可容忍"),
    ("INT4 (W4A16)", "竞争力超预期", "在许多任务与 8bit 相当"),
    ("FP4 (B200)", "9000 TFLOPS 峰值", "重写大规模推理经济学"),
]
yy = Inches(2.45)
for a, b, c in conclusions:
    add_rect(s, xi, yy, Inches(1.6), Inches(0.75), COLOR["highlight"])
    add_text(s, xi, yy, Inches(1.6), Inches(0.75), a, size=12, bold=True,
             color=COLOR["white"], align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, xi + Inches(1.75), yy, Inches(2.2), Inches(0.4), b,
             size=12, bold=True, color=COLOR["primary"])
    add_text(s, xi + Inches(1.75), yy + Inches(0.38), Inches(2.2), Inches(0.4), c,
             size=9.5, color=COLOR["dark"])
    yy += Inches(0.87)

add_footer(s, "arXiv 2411.02355 · NVIDIA 2025 · Lyceum 2026")


# =============================================================
# Slide 10 — GPU util & power
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "能耗视角", "GPU 利用率提升的代价与收益：非线性功率曲线", 10, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "05_util_power.png"),
          Inches(0.6), Inches(1.45), Inches(8.3), Inches(4.9))

xi = Inches(9.1)
add_rect(s, xi, Inches(1.45), Inches(3.7), Inches(4.9), COLOR["lightbg"])
add_text(s, xi + Inches(0.2), Inches(1.55), Inches(3.4), Inches(0.4),
         "三条定律", size=14, bold=True, color=COLOR["primary"])

laws = [
    ("空载 ≠ 0W", "H100 空载仍 80–120W\n（基础+风扇+HBM refresh）"),
    ("功率增长 < 吞吐增长", "利用率 30%→80%\n功率 +40% / 吞吐 +250%"),
    ("能耗效率存在甜点", "tokens/kWh 在 60%–80%\n利用率区间达到最优"),
]
yy = Inches(2.1)
for t, b in laws:
    add_text(s, xi + Inches(0.2), yy, Inches(3.4), Inches(0.35),
             "→ " + t, size=12, bold=True, color=COLOR["highlight"])
    add_text(s, xi + Inches(0.4), yy + Inches(0.4), Inches(3.2), Inches(0.9),
             b, size=10.5, color=COLOR["dark"], line_spacing=1.35)
    yy += Inches(1.35)

add_footer(s, "IEA Energy & AI 2025 · Spheron Network 2026")


# =============================================================
# Slide 11 — Sensitivity
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "量化模型", "$/Mtoken 敏感性：吞吐是最大杠杆（弹性 ≈ 1.0）", 11, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "08_sensitivity.png"),
          Inches(0.6), Inches(1.45), Inches(8.3), Inches(4.7))

# formula card
xi = Inches(9.1)
add_rect(s, xi, Inches(1.45), Inches(3.7), Inches(4.7), COLOR["primary"])
add_text(s, xi + Inches(0.25), Inches(1.55), Inches(3.3), Inches(0.4),
         "成本解析式", size=14, bold=True, color=COLOR["white"])
add_text(s, xi + Inches(0.25), Inches(2.0), Inches(3.3), Inches(1.5),
         "C($/Mtoken) =\n  [ C_hw/hr  +  P_IT × PUE × p_e ]\n  ÷  T_effective × 10⁶",
         size=12, color=COLOR["white"], font=FONT_EN, line_spacing=1.6)

add_text(s, xi + Inches(0.25), Inches(3.8), Inches(3.3), Inches(0.4),
         "变量说明", size=12, bold=True, color=COLOR["highlight"])
vars_info = [
    ("C_hw/hr", "硬件摊销（云价或折旧）"),
    ("P_IT", "服务器 IT 功耗 (kW)"),
    ("PUE", "数据中心电能效率"),
    ("p_e", "电价 ($/kWh)"),
    ("T_effective", "有效吞吐 = 原始吞吐\n× SLO达成率 × 质量保持"),
]
yy = Inches(4.2)
for k, v in vars_info:
    add_text(s, xi + Inches(0.3), yy, Inches(1.1), Inches(0.3),
             k, size=10, bold=True, color=COLOR["highlight"], font=FONT_EN)
    add_text(s, xi + Inches(1.4), yy, Inches(2.2), Inches(0.4),
             v, size=9.5, color=COLOR["white"], line_spacing=1.25)
    yy += Inches(0.35)

add_footer(s, "Spheron 2026 · Thunder Said Energy 2025")


# =============================================================
# Slide 12 — CPEI definition
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "核心提案", "CPEI：推理优化效果的统一评价指标", 12, TOTAL_PAGES)

# formula hero
add_rect(s, Inches(0.6), Inches(1.55), Inches(12.1), Inches(2.1), COLOR["primary"])
add_text(s, Inches(0.85), Inches(1.75), Inches(5), Inches(0.4),
         "CPEI · Cost-Performance Efficiency Index",
         size=14, bold=True, color=COLOR["highlight"], font=FONT_EN)
add_text(s, Inches(0.85), Inches(2.25), Inches(11.5), Inches(0.9),
         "CPEI  =   (Goodput × Quality_Retention)  ÷  ($/Mtoken × J/token_norm)",
         size=22, bold=True, color=COLOR["white"], font=FONT_EN)
add_text(s, Inches(0.85), Inches(3.15), Inches(11.5), Inches(0.4),
         "分子：真实交付的有价值 token  ·  分母：每 token 的综合成本（钱 × 电）",
         size=12, color=COLOR["softblue"])

# four pillars
pillars = [
    ("G_SLO", "满足 SLO 的 Goodput", "以用户体验为前提的吞吐", COLOR["primary"]),
    ("Q_ret", "质量保持率", "vs baseline 的评测分数比", COLOR["accent"]),
    ("C_eff", "有效 $/Mtoken", "硬件 + 电力 / 真实吞吐", COLOR["highlight"]),
    ("E_norm", "归一化能耗", "tokens/kWh 相对 baseline", COLOR["success"]),
]
pw = Inches(2.9)
pg = Inches(0.15)
x_cur = Inches(0.6)
y_p = Inches(3.95)
for k, t, d, c in pillars:
    add_rect(s, x_cur, y_p, pw, Inches(1.8), COLOR["white"], line=c)
    add_rect(s, x_cur, y_p, pw, Inches(0.5), c)
    add_text(s, x_cur, y_p, pw, Inches(0.5),
             k, size=14, bold=True, color=COLOR["white"],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=FONT_EN)
    add_text(s, x_cur + Inches(0.15), y_p + Inches(0.6), pw - Inches(0.3), Inches(0.4),
             t, size=12, bold=True, color=COLOR["dark"])
    add_text(s, x_cur + Inches(0.15), y_p + Inches(1.0), pw - Inches(0.3), Inches(0.75),
             d, size=10, color=COLOR["muted"], line_spacing=1.35)
    x_cur += pw + pg

# design principles
add_text(s, Inches(0.6), Inches(6.0), Inches(12.1), Inches(0.4),
         "四大设计原则  ·  端到端  ·  可比较  ·  抗作弊  ·  可分解",
         size=13, bold=True, color=COLOR["primary"])
add_text(s, Inches(0.6), Inches(6.4), Inches(12.1), Inches(0.7),
         "防止「提速掉精度」或「高吞吐低 Goodput」钻空子：质量与 SLO 作为硬约束进入分子。",
         size=11, color=COLOR["dark"])

add_footer(s, "研究组原创提案 · 参考 DistServe goodput / MFU / PUE 体系")


# =============================================================
# Slide 13 — CPEI application & scores
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "CPEI 应用", "把优化堆栈放到同一把尺子上量", 13, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "10_cpei_scores.png"),
          Inches(0.6), Inches(1.45), Inches(8.2), Inches(4.5))

xi = Inches(8.9)
add_rect(s, xi, Inches(1.45), Inches(3.9), Inches(4.5), COLOR["lightbg"])
add_text(s, xi + Inches(0.2), Inches(1.55), Inches(3.6), Inches(0.4),
         "四类应用场景", size=14, bold=True, color=COLOR["primary"])
cases = [
    ("① 立项", "预期 CPEI ≥ 2× 才立项"),
    ("② 选型", "引擎 / 硬件 / 精度横向对比"),
    ("③ 灰度", "上线期监控 CPEI 波动"),
    ("④ ROI", "H100→B200 升级的真实回报"),
]
yy = Inches(2.05)
for k, v in cases:
    add_rect(s, xi + Inches(0.2), yy, Inches(0.95), Inches(0.6), COLOR["highlight"])
    add_text(s, xi + Inches(0.2), yy, Inches(0.95), Inches(0.6),
             k, size=12, bold=True, color=COLOR["white"],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, xi + Inches(1.3), yy + Inches(0.12), Inches(2.5), Inches(0.5),
             v, size=11, color=COLOR["dark"])
    yy += Inches(0.78)

# bottom call-out
add_rect(s, Inches(0.6), Inches(6.05), Inches(12.1), Inches(1.05), COLOR["softoran"])
add_text(s, Inches(0.85), Inches(6.15), Inches(11.8), Inches(0.4),
         "阅读方式", size=12, bold=True, color=COLOR["highlight"])
add_text(s, Inches(0.85), Inches(6.5), Inches(11.8), Inches(0.55),
         "从 Baseline 到 B200+FP4 的 62× CPEI 提升，不是吞吐 62×，而是"
         "吞吐 × 质量 × 1/成本 × 1/能耗的复合效率。",
         size=11, color=COLOR["dark"], line_spacing=1.4)

add_footer(s, "内部测算 · 基于第 7 页优化栈数据")


# =============================================================
# Slide 14 — Radar dashboard
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "CPEI 仪表盘", "单数字便于汇报，五维度便于定位", 14, TOTAL_PAGES)

add_image(s, os.path.join(CHART_DIR, "09_cpei_radar.png"),
          Inches(0.5), Inches(1.4), Inches(7.3), Inches(5.5))

# right — dimensions table
xi = Inches(7.9)
add_text(s, xi, Inches(1.55), Inches(5), Inches(0.4),
         "五维度阈值参考", size=14, bold=True, color=COLOR["primary"])

headers = ["维度", "指标", "目标阈值"]
rows_data = [
    ["性能", "Goodput (P95 SLO)", "≥ 2× baseline"],
    ["成本", "$/Mtoken", "≤ 50% baseline"],
    ["效率", "MFU × MBU 复合", "≥ 30% (decode)"],
    ["能耗", "Tokens / kWh", "≥ 2× baseline"],
    ["质量", "MMLU/GSM8K 保持率", "≥ 99%"],
]
col_widths = [Inches(1.0), Inches(2.3), Inches(1.6)]
xx = [xi, xi + col_widths[0], xi + col_widths[0] + col_widths[1]]
# header
yy = Inches(2.0)
for i, h in enumerate(headers):
    add_rect(s, xx[i], yy, col_widths[i], Inches(0.4), COLOR["primary"])
    add_text(s, xx[i], yy, col_widths[i], Inches(0.4),
             h, size=11, bold=True, color=COLOR["white"],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
yy += Inches(0.4)
for r_idx, row in enumerate(rows_data):
    fill = COLOR["softblue"] if r_idx % 2 == 0 else COLOR["white"]
    for i, cell in enumerate(row):
        add_rect(s, xx[i], yy, col_widths[i], Inches(0.52), fill, line=COLOR["muted"])
        add_text(s, xx[i], yy, col_widths[i], Inches(0.52),
                 cell, size=11, color=COLOR["dark"],
                 align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    yy += Inches(0.52)

add_text(s, xi, Inches(5.6), Inches(5), Inches(0.8),
         "诊断用法：某项没达阈值 → 精准定位瓶颈\n"
         "例：CPEI 未提升且 MBU 低 → 查 KV-cache / 量化",
         size=11, color=COLOR["highlight"], line_spacing=1.4)

add_footer(s, "CPEI 五维仪表盘 · 研究组定义")


# =============================================================
# Slide 15 — Roadmap / Next
# =============================================================
s = prs.slides.add_slide(BLANK)
add_page_header(s, "行动建议", "下一步：把 CPEI 落成一把默认尺子", 15, TOTAL_PAGES)

# three columns: now / next / later
cols = [
    ("Q2 2026  ·  现在",
     "沉淀基线与工具",
     [
         "1. 在现网服务上测量 5 项核心指标的基线",
         "2. 编写 CPEI 计算工具（Prometheus 导出器）",
         "3. 用 CPEI 回顾近 3 个上线的优化项目",
         "4. 建立团队内公开的 CPEI Leaderboard",
     ], COLOR["primary"]),
    ("Q3 2026  ·  下一步",
     "技术验证与投入",
     [
         "1. 评估 vLLM → SGLang / TRT-LLM 切换",
         "2. FP8 全链路上线；评估 INT4 长尾场景",
         "3. 试点 PD 分离架构（DistServe 路线）",
         "4. 把 PUE / 电价纳入运维看板",
     ], COLOR["accent"]),
    ("H2 2026  ·  远期",
     "硬件与架构升级",
     [
         "1. B200 / B300 FP4 生产化",
         "2. KV-cache 跨请求 / 跨节点复用",
         "3. 推理专用 ASIC（Groq/Rubin）评估",
         "4. CPEI 推广到跨 BU 的统一采购谈判",
     ], COLOR["highlight"]),
]
cw = Inches(4.0)
cg = Inches(0.15)
x_cur = Inches(0.55)
for phase, tag, items, c in cols:
    add_rect(s, x_cur, Inches(1.5), cw, Inches(5.3), COLOR["white"], line=c)
    add_rect(s, x_cur, Inches(1.5), cw, Inches(0.7), c)
    add_text(s, x_cur, Inches(1.5), cw, Inches(0.7),
             phase, size=13, bold=True, color=COLOR["white"],
             align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    add_text(s, x_cur + Inches(0.25), Inches(2.35), cw - Inches(0.5), Inches(0.4),
             tag, size=14, bold=True, color=c)
    # items
    yy = Inches(2.85)
    for it in items:
        add_rect(s, x_cur + Inches(0.25), yy + Inches(0.13), Inches(0.08), Inches(0.08), c)
        add_text(s, x_cur + Inches(0.45), yy, cw - Inches(0.6), Inches(0.8),
                 it, size=10.5, color=COLOR["dark"], line_spacing=1.4)
        yy += Inches(0.62)
    x_cur += cw + cg

add_text(s, Inches(0.6), Inches(6.95), Inches(12.1), Inches(0.4),
         "一句话收尾：用 CPEI 统一视角，我们就能用同一套财务语言讨论每一次推理优化。",
         size=12, bold=True, color=COLOR["primary"], align=PP_ALIGN.CENTER)

add_footer(s, "推理优化研究组 · 2026-05-13")


# =============================================================
# Save
# =============================================================
out = os.path.join(HERE, "LLM推理成本与CPEI评价-汇报.pptx")
prs.save(out)
print("saved:", out)
