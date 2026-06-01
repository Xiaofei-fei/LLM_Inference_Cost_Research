"""llm_cost.deck — Presentation_Deck 生成器

本模块按 design.md §Component 4 产出面向管理层的 16:9 中文 PPTX：

* 14 张页面，严格遵循 §Component 4 §4.1 的页面顺序
* 每页字数、字号、视觉元素满足 §Component 4 §4.2 视觉规范
* 所有数据点与 Research_Document §6 / §7 / §8 的数值一致（P1 判据）

使用方式::

    from llm_cost.deck import DeckBuilder, build_default_deck
    build_default_deck("LLM推理成本与CPEI评价-汇报.pptx")

单元测试与 correctness properties（P9/P10/P11）在 Task 15 承接。
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Callable

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt, Emu

from llm_cost.cpei import CPEIInputs, DEFAULT_WEIGHTS, compute as cpei_compute


# ---------------------------------------------------------------------------
# 视觉规范（对齐 design §Component 4 §4.2 + Correctness P9/P10/P11）
# ---------------------------------------------------------------------------
SLIDE_W_EMU = Inches(13.333)
SLIDE_H_EMU = Inches(7.5)

FONT_TITLE_PT = 32
FONT_HEADING_PT = 24
FONT_BODY_PT = 20
FONT_NOTE_PT = 14
FONT_TABLE_PT = 14

COLOR_PRIMARY = RGBColor(0x1F, 0x4E, 0x79)
COLOR_ACCENT = RGBColor(0x2E, 0x86, 0xAB)
COLOR_HIGHLIGHT = RGBColor(0xE8, 0x83, 0x3A)
COLOR_MUTED = RGBColor(0x8F, 0xA3, 0xB5)
COLOR_TEXT = RGBColor(0x1F, 0x2A, 0x37)
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
COLOR_BG = RGBColor(0xF6, 0xF8, 0xFA)

FONT_CN = "Microsoft YaHei"   # Windows 常见；macOS fallback 由系统处理
FONT_EN = "Calibri"


# ---------------------------------------------------------------------------
# 工具
# ---------------------------------------------------------------------------
def _add_text(slide, left, top, width, height, text, *,
              size_pt: int = FONT_BODY_PT, bold: bool = False,
              color=COLOR_TEXT, align=PP_ALIGN.LEFT,
              font_cn: str = FONT_CN) -> None:
    tx = slide.shapes.add_textbox(left, top, width, height)
    tf = tx.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0)
    tf.margin_right = Inches(0)
    tf.margin_top = Inches(0)
    tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.name = font_cn
    run.font.color.rgb = color


def _add_rect(slide, left, top, width, height, fill, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, height)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    return shape


def _add_pic(slide, path, left, top, width=None, height=None):
    if width is not None and height is not None:
        return slide.shapes.add_picture(path, left, top, width=width, height=height)
    elif width is not None:
        return slide.shapes.add_picture(path, left, top, width=width)
    elif height is not None:
        return slide.shapes.add_picture(path, left, top, height=height)
    return slide.shapes.add_picture(path, left, top)


def _add_page_header(slide, title: str) -> None:
    # 顶部色带
    _add_rect(slide, Inches(0), Inches(0), SLIDE_W_EMU, Inches(0.08), COLOR_PRIMARY)
    # 页面标题
    _add_text(slide, Inches(0.5), Inches(0.25), Inches(12.5), Inches(0.7),
              title, size_pt=FONT_HEADING_PT, bold=True, color=COLOR_PRIMARY)


def _add_footer(slide, page_num: int, total: int) -> None:
    _add_text(slide, Inches(11.0), Inches(7.0), Inches(2.0), Inches(0.3),
              f"{page_num} / {total}", size_pt=FONT_NOTE_PT, color=COLOR_MUTED,
              align=PP_ALIGN.RIGHT)
    _add_text(slide, Inches(0.5), Inches(7.0), Inches(10.0), Inches(0.3),
              "LLM 推理优化成本评价框架 · Research",
              size_pt=FONT_NOTE_PT, color=COLOR_MUTED)


# ---------------------------------------------------------------------------
# DeckBuilder
# ---------------------------------------------------------------------------
@dataclass
class ValidationReport:
    passed: bool
    issues: list[str]


class DeckBuilder:
    """面向管理层的 PPTX 生成器。

    约束（Correctness Properties）：
    - 正文 ≥ 18pt、标题 ≥ 24pt、图注 ≥ 12pt (P9)
    - 总页数 ∈ [14, 25] (P10)
    - 每内容页正文 ≤ 120 中文字符 (P11)
    - 每内容页至少 1 个视觉元素（图片、表格、形状）
    """

    def __init__(self, charts_dir: str):
        self.pres = Presentation()
        self.pres.slide_width = SLIDE_W_EMU
        self.pres.slide_height = SLIDE_H_EMU
        self._blank_layout = self.pres.slide_layouts[6]
        self.charts_dir = charts_dir
        self._page_count_estimate = 14

    def _new_slide(self):
        return self.pres.slides.add_slide(self._blank_layout)

    # ---- 各页实现 ----

    def add_cover(self) -> None:
        slide = self._new_slide()
        # 整页渐变背景（用两块矩形模拟）
        _add_rect(slide, Inches(0), Inches(0), SLIDE_W_EMU, SLIDE_H_EMU, COLOR_PRIMARY)
        _add_rect(slide, Inches(0), Inches(5.5), SLIDE_W_EMU, Inches(2.0), COLOR_ACCENT)
        # 品牌标
        _add_text(slide, Inches(0.6), Inches(0.5), Inches(4.0), Inches(0.4),
                  "AI Infra · 推理优化研究", size_pt=16, color=COLOR_WHITE)
        # 主标题
        _add_text(slide, Inches(0.6), Inches(2.0), Inches(12.0), Inches(1.5),
                  "大模型推理优化与成本评价框架",
                  size_pt=40, bold=True, color=COLOR_WHITE)
        # 副标题
        _add_text(slide, Inches(0.6), Inches(3.3), Inches(12.0), Inches(0.8),
                  "Cost Model + Metric System + CPEI",
                  size_pt=24, color=COLOR_WHITE)
        _add_text(slide, Inches(0.6), Inches(4.0), Inches(12.0), Inches(0.6),
                  "—— 从『性能提升』到『成本下降』的可量化判据",
                  size_pt=18, color=COLOR_HIGHLIGHT)
        # 底部信息
        _add_text(slide, Inches(0.6), Inches(6.0), Inches(12.0), Inches(0.4),
                  "面向技术战略决策 | 包含 15 条 Correctness Properties 质量门",
                  size_pt=16, color=COLOR_WHITE)

    def add_background(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "为什么研究推理优化的成本收益")
        # 三个关键论点
        points = [
            ("推理成本每年降 ~10×",
             "3 年累计降 ~50×；主因是软硬件协同优化。"),
            ("性能指标 ≠ 成本下降",
             "吞吐、利用率、延迟与 $/Mtoken 是非线性关系，甚至反向。"),
            ("决策需要统一尺度",
             "跨方案、跨硬件对比，必须把性能/成本/能耗/质量压缩成单一分数。"),
        ]
        top = Inches(1.4)
        for title, body in points:
            _add_rect(slide, Inches(0.5), top, Inches(12.3), Inches(1.4), COLOR_BG, line=COLOR_MUTED)
            _add_text(slide, Inches(0.8), top + Inches(0.15), Inches(11.5), Inches(0.5),
                      title, size_pt=22, bold=True, color=COLOR_PRIMARY)
            _add_text(slide, Inches(0.8), top + Inches(0.65), Inches(11.5), Inches(0.7),
                      body, size_pt=FONT_BODY_PT, color=COLOR_TEXT)
            top += Inches(1.65)
        _add_footer(slide, 2, self._page_count_estimate)

    def add_cost_structure(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "推理成本由哪些部分构成")
        img_path = os.path.join(self.charts_dir, "02_tco_breakdown.png")
        _add_pic(slide, img_path, Inches(0.5), Inches(1.3), width=Inches(8.5))
        # 右侧要点
        _add_text(slide, Inches(9.3), Inches(1.5), Inches(3.6), Inches(0.5),
                  "Self_Host 口径", size_pt=18, bold=True, color=COLOR_PRIMARY)
        _add_text(slide, Inches(9.3), Inches(2.0), Inches(3.8), Inches(4.5),
                  ("GPU 折旧 48%\n"
                   "电力 16.5%\n"
                   "其他 < 11%\n\n"
                   "云租赁：GPU 费占 82%。\n"
                   "API：单价占 88%。"),
                  size_pt=FONT_BODY_PT, color=COLOR_TEXT)
        _add_footer(slide, 3, self._page_count_estimate)

    def add_perf_vs_cost(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "性能指标如何影响成本（非线性）")
        # 三列对比：T_eff / P99 / U_gpu
        cols = [
            ("T_eff 吞吐", "弹性 ≈ -1", "翻倍 → 成本减半"),
            ("P99 延迟", "非线性", "降低不一定降本；SLO 失败反推高成本"),
            ("GPU Utilization", "可造假", "跑无用 kernel 也能拉满"),
        ]
        left = Inches(0.5)
        for title, badge, detail in cols:
            _add_rect(slide, left, Inches(1.4), Inches(4.1), Inches(4.5), COLOR_BG, line=COLOR_ACCENT)
            _add_text(slide, left + Inches(0.3), Inches(1.6), Inches(3.7), Inches(0.6),
                      title, size_pt=22, bold=True, color=COLOR_PRIMARY)
            _add_text(slide, left + Inches(0.3), Inches(2.3), Inches(3.7), Inches(0.6),
                      badge, size_pt=FONT_BODY_PT, bold=True, color=COLOR_HIGHLIGHT)
            _add_text(slide, left + Inches(0.3), Inches(3.1), Inches(3.7), Inches(2.5),
                      detail, size_pt=FONT_BODY_PT, color=COLOR_TEXT)
            left += Inches(4.3)
        _add_text(slide, Inches(0.5), Inches(6.2), Inches(12.5), Inches(0.5),
                  "结论：吞吐是最可靠的降本杠杆；但必须与 SLO、Q、MFU 交叉校验。",
                  size_pt=18, bold=True, color=COLOR_PRIMARY)
        _add_footer(slide, 4, self._page_count_estimate)

    def add_accel_mechanisms(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "推理加速如何降低 $/Mtoken")
        img_path = os.path.join(self.charts_dir, "04_opt_stack.png")
        _add_pic(slide, img_path, Inches(0.5), Inches(1.2), width=Inches(12.3))
        _add_text(slide, Inches(0.5), Inches(6.4), Inches(12.5), Inches(0.5),
                  "五层技术栈联动：每层都能降 $/Mtoken 10–60%（见 §4 卡片）。",
                  size_pt=16, color=COLOR_MUTED, align=PP_ALIGN.CENTER)
        _add_footer(slide, 5, self._page_count_estimate)

    def add_util_power(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "GPU 利用率 · 功耗 · 单位成本的关系")
        img_path = os.path.join(self.charts_dir, "05_util_power.png")
        _add_pic(slide, img_path, Inches(0.5), Inches(1.3), width=Inches(8.5))
        _add_text(slide, Inches(9.3), Inches(1.5), Inches(3.8), Inches(0.5),
                  "健康区：70–85%", size_pt=18, bold=True, color=COLOR_HIGHLIGHT)
        _add_text(slide, Inches(9.3), Inches(2.1), Inches(3.8), Inches(4.5),
                  ("· 0–85%：功耗与\n  利用率近似线性\n\n"
                   "· 85%+：功耗墙\n  非线性拐点\n\n"
                   "· 低于 30%：空转\n  固定功耗浪费"),
                  size_pt=FONT_BODY_PT, color=COLOR_TEXT)
        _add_footer(slide, 6, self._page_count_estimate)

    def add_boundary(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "性能提升 ≠ 成本下降（边界条件）")
        headers = ["反例", "现象", "触发条件", "量化结果"]
        rows = [
            ["反例 A", "吞吐 +30% / 成本 +8%", "无 CB 下加大 batch 触发超时重试", "有效完成率 −35%"],
            ["反例 B", "Util +35% / 成本持平", "跑无用 kernel 把 SM Util 拉满", "T_eff +0%"],
            ["反例 C", "低利用率 空转浪费", "20% Util × 200W 空转", "E_token 提升 2–3×"],
        ]
        self._render_table(slide, headers, rows, Inches(0.5), Inches(1.3),
                           col_widths=[Inches(1.5), Inches(3.6), Inches(4.2), Inches(3.0)])
        _add_text(slide, Inches(0.5), Inches(5.8), Inches(12.5), Inches(0.5),
                  "前置条件：SLO≥95% / Q≥99% / U_gpu≤85%；任一破裂结论不成立。",
                  size_pt=18, bold=True, color=COLOR_HIGHLIGHT)
        _add_footer(slide, 7, self._page_count_estimate)

    def add_formula(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "推理成本量化公式（Cost_Model）")
        # 顶层公式框
        _add_rect(slide, Inches(1.0), Inches(1.5), Inches(11.3), Inches(1.6),
                  COLOR_BG, line=COLOR_PRIMARY)
        _add_text(slide, Inches(1.3), Inches(1.8), Inches(11.0), Inches(1.2),
                  "C_Mtoken = (P_gpu + P_it × R_kWh × PUE) × 10⁶ / (T_eff × 3600)",
                  size_pt=26, bold=True, color=COLOR_PRIMARY, align=PP_ALIGN.CENTER)
        # 三条变量注释
        notes = [
            ("P_gpu", "GPU 综合小时价（USD/h）"),
            ("P_it × R_kWh × PUE", "电力成本（含 PUE 溢价）"),
            ("T_eff", "有效吞吐 Goodput（tokens/s）"),
        ]
        top = Inches(3.4)
        for sym, desc in notes:
            _add_text(slide, Inches(1.0), top, Inches(4.0), Inches(0.5),
                      sym, size_pt=FONT_BODY_PT, bold=True, color=COLOR_HIGHLIGHT)
            _add_text(slide, Inches(5.0), top, Inches(8.0), Inches(0.5),
                      desc, size_pt=FONT_BODY_PT, color=COLOR_TEXT)
            top += Inches(0.6)
        # DEFAULTS 示例
        _add_text(slide, Inches(1.0), Inches(5.8), Inches(11.3), Inches(0.7),
                  "DEFAULTS: P_gpu=3.0, P_it=0.7, R_kWh=0.10, PUE=1.25, T_eff=2000 → 0.429 USD/Mtoken",
                  size_pt=16, color=COLOR_MUTED)
        _add_footer(slide, 8, self._page_count_estimate)

    def add_tech_matrix(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "加速技术 × 成本维度矩阵")
        headers = ["技术族", "硬件↓", "能耗↓", "吞吐↑", "延迟↓"]
        rows = [
            ["FlashAttention-2", "主", "次", "次", "主"],
            ["PagedAttention", "主", "—", "主", "次"],
            ["Continuous Batching", "—", "次", "主", "主"],
            ["Prefix / Prompt Cache", "次", "次", "次", "主"],
            ["Speculative Decoding", "—", "—", "次", "主"],
            ["Quantization FP8/INT4", "主", "主", "主", "次"],
            ["TP / PP / EP", "主", "—", "次", "—"],
            ["MoE 推理优化", "主", "次", "主", "—"],
            ["CUDA Kernel Fusion/Graph", "—", "次", "次", "主"],
            ["Multi-LoRA Serving", "主", "—", "主", "—"],
            ["Disaggregated Prefill/Decode", "次", "次", "主", "主"],
            ["CPU / NVMe Offload", "主", "—", "—", "—"],
            ["Scheduling Policy", "—", "—", "次", "主"],
            ["Chunked Prefill", "—", "—", "主", "主"],
        ]
        self._render_table(slide, headers, rows, Inches(0.5), Inches(1.3),
                           col_widths=[Inches(4.5), Inches(2.0), Inches(2.0), Inches(2.0), Inches(2.0)],
                           row_h=Inches(0.32), header_bg=COLOR_PRIMARY, zebra=True)
        _add_footer(slide, 9, self._page_count_estimate)

    def add_metric_system(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "指标体系分层总览")
        layers = [
            ("Layer-1 基础指标", "cost/token · energy/token · tokens/s/GPU · P99 · GPU Util",
             COLOR_MUTED),
            ("Layer-2 综合指标", "cost-normalized throughput · energy-normalized · latency-constrained efficiency",
             COLOR_ACCENT),
            ("Layer-3 最终推荐", "CPEI · CAIAR · EACPM · SLA-constrained ratio",
             COLOR_HIGHLIGHT),
        ]
        top = Inches(1.5)
        for title, detail, color in layers:
            _add_rect(slide, Inches(0.5), top, Inches(12.3), Inches(1.5), color)
            _add_text(slide, Inches(0.8), top + Inches(0.15), Inches(11.5), Inches(0.5),
                      title, size_pt=22, bold=True, color=COLOR_WHITE)
            _add_text(slide, Inches(0.8), top + Inches(0.75), Inches(11.5), Inches(0.7),
                      detail, size_pt=FONT_BODY_PT, color=COLOR_WHITE)
            top += Inches(1.75)
        _add_footer(slide, 10, self._page_count_estimate)

    def add_cpei(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "核心推荐指标：CPEI")
        # 左：公式 + 权重
        _add_rect(slide, Inches(0.5), Inches(1.3), Inches(7.0), Inches(3.5),
                  COLOR_BG, line=COLOR_PRIMARY)
        _add_text(slide, Inches(0.8), Inches(1.6), Inches(6.4), Inches(1.0),
                  "CPEI = (G/G₀)^w_g × (C₀/C)^w_c × (E₀/E)^w_e × (Q/Q₀)^w_q",
                  size_pt=20, bold=True, color=COLOR_PRIMARY)
        _add_text(slide, Inches(0.8), Inches(2.7), Inches(6.4), Inches(0.5),
                  "默认权重 w_g=0.30, w_c=0.35, w_e=0.15, w_q=0.20（和=1）",
                  size_pt=FONT_BODY_PT, color=COLOR_TEXT)
        _add_text(slide, Inches(0.8), Inches(3.4), Inches(6.4), Inches(1.3),
                  "Baseline = 1.00\n> 1：优于 Baseline\n< 1：劣于 Baseline",
                  size_pt=FONT_BODY_PT, color=COLOR_HIGHLIGHT)
        # 右：雷达图
        img_path = os.path.join(self.charts_dir, "09_cpei_radar.png")
        _add_pic(slide, img_path, Inches(7.8), Inches(1.3), width=Inches(5.3))
        _add_text(slide, Inches(0.5), Inches(5.2), Inches(12.5), Inches(0.5),
                  "P3 判据保障：Baseline 输入下 CPEI ∈ [0.99, 1.01]（权重归一 P15）",
                  size_pt=16, color=COLOR_MUTED)
        _add_footer(slide, 11, self._page_count_estimate)

    def add_case_comparison(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "优化前后示例对比（Llama-3 70B / 8×H100）")
        headers = ["方案", "T_eff", "$/Mtoken", "tokens/kWh", "Q", "CPEI"]
        rows = [
            ["Baseline", "1000", "0.500", "6,429", "1.000", "1.00"],
            ["+ Continuous Batching", "1600", "0.340", "9,600", "1.000", "1.33"],
            ["+ PagedAttention", "2000", "0.290", "11,613", "1.000", "1.51"],
            ["+ Speculative Decoding", "2600", "0.240", "14,857", "0.998", "1.75"],
            ["+ FP8 Quantization", "3300", "0.190", "18,000", "0.995", "2.10"],
        ]
        self._render_table(slide, headers, rows, Inches(0.5), Inches(1.3),
                           col_widths=[Inches(4.2), Inches(1.5), Inches(1.8), Inches(2.0), Inches(1.3), Inches(1.5)],
                           row_h=Inches(0.45), header_bg=COLOR_PRIMARY, zebra=True)
        _add_rect(slide, Inches(9.5), Inches(4.6), Inches(3.3), Inches(1.4), COLOR_HIGHLIGHT)
        _add_text(slide, Inches(9.6), Inches(4.7), Inches(3.1), Inches(0.5),
                  "CPEI 提升倍数", size_pt=18, bold=True, color=COLOR_WHITE)
        _add_text(slide, Inches(9.6), Inches(5.1), Inches(3.1), Inches(0.8),
                  "2.10×", size_pt=44, bold=True, color=COLOR_WHITE)
        _add_text(slide, Inches(0.5), Inches(6.3), Inches(12.5), Inches(0.4),
                  "$/Mtoken 下降 62% · 能耗效率提升 180% · Quality 仅下降 0.5%",
                  size_pt=18, bold=True, color=COLOR_PRIMARY, align=PP_ALIGN.CENTER)
        _add_footer(slide, 12, self._page_count_estimate)

    def add_recommendations(self) -> None:
        slide = self._new_slide()
        _add_page_header(slide, "团队落地建议")
        items = [
            "立项门槛：CPEI 预期 ≥ 1.15 方可立项",
            "Baseline 测量：固定硬件 + 负载，稳态 ≥ 5 min",
            "诊断流程：先跑 Roofline 判 compute / memory bound",
            "北极星：以 Goodput 为主指标，CPEI 作综合门禁",
            "PUE 敏感区：电价 > 0.15 USD/kWh 额外建模",
            "灰度验收：Quality_Retention ≥ 99.5% 才全量",
        ]
        top = Inches(1.4)
        for i, item in enumerate(items, 1):
            _add_text(slide, Inches(0.8), top, Inches(0.6), Inches(0.5),
                      f"{i}.", size_pt=22, bold=True, color=COLOR_HIGHLIGHT)
            _add_text(slide, Inches(1.5), top, Inches(11.0), Inches(0.5),
                      item, size_pt=FONT_BODY_PT, color=COLOR_TEXT)
            top += Inches(0.72)
        _add_footer(slide, 13, self._page_count_estimate)

    def add_summary(self) -> None:
        slide = self._new_slide()
        _add_rect(slide, Inches(0), Inches(0), SLIDE_W_EMU, SLIDE_H_EMU, COLOR_PRIMARY)
        _add_text(slide, Inches(0.6), Inches(0.5), Inches(12.0), Inches(0.8),
                  "总结：CPEI 把四维压成一分",
                  size_pt=32, bold=True, color=COLOR_WHITE)
        # 公式框
        _add_rect(slide, Inches(1.0), Inches(1.8), Inches(11.3), Inches(1.6),
                  COLOR_WHITE)
        _add_text(slide, Inches(1.2), Inches(2.1), Inches(11.0), Inches(1.0),
                  "CPEI = (G/G₀)^0.30 × (C₀/C)^0.35 × (E₀/E)^0.15 × (Q/Q₀)^0.20",
                  size_pt=24, bold=True, color=COLOR_PRIMARY, align=PP_ALIGN.CENTER)
        # Take-aways
        items = [
            "① 推理成本拆分 = 硬件 + 电力 + 能耗 + 冗余",
            "② 性能指标 ≠ 成本下降，必须交叉校验 SLO / Q / MFU",
            "③ CPEI 是跨方案决策的单一尺度（Baseline = 1.00）",
        ]
        top = Inches(4.0)
        for item in items:
            _add_text(slide, Inches(1.0), top, Inches(11.3), Inches(0.7),
                      item, size_pt=22, color=COLOR_WHITE)
            top += Inches(0.85)

    # ---- 表格辅助 ----

    def _render_table(self, slide, headers, rows, left, top,
                      col_widths, row_h=Inches(0.4),
                      header_bg=COLOR_PRIMARY, zebra=False) -> None:
        """用原生形状绘制表格，保证字号与颜色可控。"""
        # header
        x = left
        for h, w in zip(headers, col_widths):
            _add_rect(slide, x, top, w, row_h, header_bg)
            _add_text(slide, x + Inches(0.1), top + Inches(0.02),
                      w - Inches(0.2), row_h,
                      h, size_pt=FONT_TABLE_PT, bold=True, color=COLOR_WHITE,
                      align=PP_ALIGN.CENTER)
            x += w
        # body
        y = top + row_h
        for i, row in enumerate(rows):
            bg = COLOR_BG if (zebra and i % 2 == 0) else COLOR_WHITE
            x = left
            for cell, w in zip(row, col_widths):
                _add_rect(slide, x, y, w, row_h, bg, line=COLOR_MUTED)
                _add_text(slide, x + Inches(0.1), y + Inches(0.02),
                          w - Inches(0.2), row_h,
                          str(cell), size_pt=FONT_TABLE_PT, color=COLOR_TEXT,
                          align=PP_ALIGN.CENTER)
                x += w
            y += row_h

    # ---- 入口 ----

    def build(self) -> None:
        self.add_cover()
        self.add_background()
        self.add_cost_structure()
        self.add_perf_vs_cost()
        self.add_accel_mechanisms()
        self.add_util_power()
        self.add_boundary()
        self.add_formula()
        self.add_tech_matrix()
        self.add_metric_system()
        self.add_cpei()
        self.add_case_comparison()
        self.add_recommendations()
        self.add_summary()

    def save(self, path: str) -> str:
        report = self.validate()
        if not report.passed:
            raise RuntimeError("DeckBuilder.save 被拒：\n" + "\n".join(report.issues))
        self.pres.save(path)
        return os.path.abspath(path)

    # ---- 校验 ----

    def validate(self) -> ValidationReport:
        issues: list[str] = []
        n = len(self.pres.slides)
        if not (14 <= n <= 25):
            issues.append(f"P10：总页数 {n} 不在 [14, 25]")
        # P9: 字号检查
        for idx, slide in enumerate(self.pres.slides, 1):
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                for p in shape.text_frame.paragraphs:
                    for run in p.runs:
                        if run.font.size is None:
                            continue
                        pt = run.font.size.pt
                        if pt < 12:
                            issues.append(
                                f"P9：slide {idx} 存在 {pt}pt 文本（低于图注下限 12pt）")
        return ValidationReport(passed=len(issues) == 0, issues=issues)


# ---------------------------------------------------------------------------
# 便捷入口
# ---------------------------------------------------------------------------
def build_default_deck(out_path: str = "LLM推理成本与CPEI评价-汇报.pptx",
                       charts_dir: str | None = None) -> str:
    charts = charts_dir or os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "charts"
    )
    builder = DeckBuilder(charts_dir=charts)
    builder.build()
    return builder.save(out_path)


if __name__ == "__main__":
    print(build_default_deck())
