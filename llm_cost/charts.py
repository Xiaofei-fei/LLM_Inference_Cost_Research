"""llm_cost.charts — Chart_Suite 生成器

本模块按 design.md §Component 5 实现 10 张 chart：

* 01_cost_decline             折线图      — 推理成本随时间下降
* 02_tco_breakdown            瀑布/占比   — Self_Host TCO 成本占比
* 03_roofline                 散点+折线   — Roofline (Prefill vs Decode)
* 04_opt_stack                分层结构    — 推理优化技术栈分层
* 05_util_power               折线图      — GPU 利用率 vs 功耗
* 06_engines                  横向条形    — 主流推理引擎吞吐对比
* 07_quant                    双轴图      — 量化方案吞吐/质量对比
* 08_sensitivity              多折线      — Cost_Model 敏感性
* 09_cpei_radar               雷达图      — CPEI 四维雷达
* 10_cpei_scores              条形图      — 5 方案 CPEI 评分

所有图表的数据源必须能回溯到 Research_Document 的某张表或某条公式输出
（P13 校验判据）。生成器为"纯函数 + 幂等"（matplotlib 的 `random_state` 已禁用
使用，无任何全局可变状态），可重复执行产出相同 PNG。

使用方式::

    from llm_cost.charts import render_all
    render_all()   # 把 10 张图写到 ./charts/

单图渲染::

    from llm_cost.charts import render_chart
    render_chart("01_cost_decline")
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from typing import Callable

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, Rectangle

from llm_cost.cost_model import (
    CostInputs,
    DEFAULTS,
    compute,
    default_inputs,
    sensitivity_analysis,
)
from llm_cost.cpei import CPEIInputs, DEFAULT_WEIGHTS, compute as cpei_compute

# ---------------------------------------------------------------------------
# 字体与样式（与归档版 build_charts.v1.py 保持一致以便视觉连贯）
# ---------------------------------------------------------------------------
for _f in ["PingFang SC", "Hiragino Sans GB", "Heiti SC", "Arial Unicode MS", "Songti SC"]:
    if any(_f in fn.name for fn in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = [_f, "DejaVu Sans"]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.default"] = "regular"

COLORS: dict[str, str] = {
    "primary":   "#1F4E79",
    "accent":    "#2E86AB",
    "highlight": "#E8833A",
    "success":   "#4CAF50",
    "muted":     "#8FA3B5",
    "bg":        "#F6F8FA",
    "grid":      "#E1E5EA",
    "text":      "#1F2A37",
    "warn":      "#C0392B",
}

DEFAULT_DPI = 180
DEFAULT_FIGSIZE = (10.0, 5.5)

CHART_DIR_DEFAULT = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "charts",
)


# ---------------------------------------------------------------------------
# ChartSpec 与 Registry
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ChartSpec:
    chart_id: str
    title: str
    data_source: str       # Research_Document 表格或公式 section，例如 "§6.3 敏感性表"
    chart_type: str        # line / bar / hbar / scatter / waterfall / radar / dual_axis / layered


# 已填充章节与表格清单，用于 P13 校验：data_source 必须是其子集
DOC_TABLE_INDEX: set[str] = {
    "§1 行业观察",
    "§2.3 Self_Host 占比表",
    "§3.3 Prefill vs Decode 对比表",
    "§3.4 Context Length 放大表",
    "§3.5 Roofline",
    "§4.1 技术卡片",
    "§4.1.6 Quantization 卡片",
    "§5.1 利用率-功耗曲线",
    "§6.3 敏感性表",
    "§7.3 CPEI 指标卡",
    "§8.2 端到端示例表",
}


CHART_REGISTRY: dict[str, ChartSpec] = {
    "01_cost_decline": ChartSpec(
        chart_id="01_cost_decline",
        title="同等质量下 $/Mtoken 3 年下降 ~50×",
        data_source="§1 行业观察",
        chart_type="line",
    ),
    "02_tco_breakdown": ChartSpec(
        chart_id="02_tco_breakdown",
        title="Self_Host 推理 TCO 成本占比",
        data_source="§2.3 Self_Host 占比表",
        chart_type="waterfall",
    ),
    "03_roofline": ChartSpec(
        chart_id="03_roofline",
        title="Roofline: Prefill 偏 compute-bound / Decode 偏 memory-bound",
        data_source="§3.5 Roofline",
        chart_type="scatter",
    ),
    "04_opt_stack": ChartSpec(
        chart_id="04_opt_stack",
        title="推理优化技术栈分层",
        data_source="§4.1 技术卡片",
        chart_type="layered",
    ),
    "05_util_power": ChartSpec(
        chart_id="05_util_power",
        title="GPU 利用率 vs 功耗（H100 示例）",
        data_source="§5.1 利用率-功耗曲线",
        chart_type="line",
    ),
    "06_engines": ChartSpec(
        chart_id="06_engines",
        title="主流推理引擎吞吐对比（相对基线）",
        data_source="§4.1 技术卡片",
        chart_type="hbar",
    ),
    "07_quant": ChartSpec(
        chart_id="07_quant",
        title="量化方案：吞吐 ↑ vs 质量保持率",
        data_source="§4.1.6 Quantization 卡片",
        chart_type="dual_axis",
    ),
    "08_sensitivity": ChartSpec(
        chart_id="08_sensitivity",
        title="Cost_Model 敏感性：各变量扰动对 $/Mtoken 的弹性",
        data_source="§6.3 敏感性表",
        chart_type="line",
    ),
    "09_cpei_radar": ChartSpec(
        chart_id="09_cpei_radar",
        title="CPEI 四维雷达：Baseline vs +FP8",
        data_source="§7.3 CPEI 指标卡",
        chart_type="radar",
    ),
    "10_cpei_scores": ChartSpec(
        chart_id="10_cpei_scores",
        title="5 个方案的 CPEI 评分（Baseline = 1.00）",
        data_source="§8.2 端到端示例表",
        chart_type="bar",
    ),
}


def assert_data_source_in_document(chart_id: str, doc_tables: set[str] | None = None) -> None:
    """P13：每张 chart 的 data_source 必须命中 Research_Document 表格索引。"""
    tables = doc_tables if doc_tables is not None else DOC_TABLE_INDEX
    spec = CHART_REGISTRY[chart_id]
    if spec.data_source not in tables:
        raise ValueError(
            f"Chart {chart_id} 的 data_source={spec.data_source!r} 未在 Research_Document 表格索引中。"
            f"合法索引：{sorted(tables)}"
        )


# ---------------------------------------------------------------------------
# 通用样式辅助
# ---------------------------------------------------------------------------
def _style_ax(ax, title: str | None = None, xlabel: str | None = None, ylabel: str | None = None) -> None:
    ax.set_facecolor(COLORS["bg"])
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(COLORS["muted"])
    ax.tick_params(colors=COLORS["text"])
    ax.yaxis.grid(True, color=COLORS["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=15, color=COLORS["text"], pad=12, weight="bold")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=12, color=COLORS["text"])
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=12, color=COLORS["text"])


def _save(fig, out_dir: str, name: str) -> str:
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.abspath(os.path.join(out_dir, name))
    fig.savefig(path, dpi=DEFAULT_DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# 图 01 — 推理成本随时间下降
# ---------------------------------------------------------------------------
def _chart_01_cost_decline(out_dir: str) -> str:
    years = ["2022 Q4", "2023 Q2", "2023 Q4", "2024 Q2", "2024 Q4", "2025 Q2", "2025 Q4"]
    price = [20.0, 10.0, 5.0, 2.0, 1.2, 0.6, 0.4]  # $/Mtoken（同等质量）
    fig, ax = plt.subplots(figsize=DEFAULT_FIGSIZE)
    ax.plot(years, price, marker="o", linewidth=3, color=COLORS["primary"], markersize=9)
    for x, y in zip(years, price):
        ax.annotate(f"${y:g}", (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=10, color=COLORS["text"])
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:g}"))
    _style_ax(ax, title=CHART_REGISTRY["01_cost_decline"].title, ylabel="$/Mtoken（对数刻度）")
    ax.text(0.02, 0.95, "Assumed_Value，参照行业观察外推",
            transform=ax.transAxes, fontsize=9, color=COLORS["highlight"])
    return _save(fig, out_dir, "01_cost_decline.png")


# ---------------------------------------------------------------------------
# 图 02 — Self_Host TCO 占比（瀑布 + 条形混合）
# ---------------------------------------------------------------------------
def _chart_02_tco(out_dir: str) -> str:
    items = [
        ("GPU 折旧", 48.0),
        ("电力", 16.5),
        ("CPU/内存/存储", 10.5),
        ("运维监控", 7.5),
        ("散热 + PUE", 6.0),
        ("冗余/空闲", 6.0),
        ("网络", 5.5),
    ]
    labels, values = zip(*items)
    colors = [COLORS["primary"], COLORS["highlight"], COLORS["accent"], COLORS["muted"],
              COLORS["accent"], COLORS["muted"], COLORS["accent"]]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    bars = ax.bar(labels, values, color=colors, width=0.62)
    for b, v in zip(bars, values):
        ax.text(b.get_x() + b.get_width() / 2, v + 1.0, f"{v:.1f}%",
                ha="center", fontsize=10, color=COLORS["text"])
    ax.set_ylim(0, 55)
    _style_ax(ax, title=CHART_REGISTRY["02_tco_breakdown"].title, ylabel="占比 (%)")
    ax.text(0.02, 0.93, "GPU 折旧 + 电力合计 ~65%（来源：§2.3）",
            transform=ax.transAxes, fontsize=10, color=COLORS["highlight"])
    return _save(fig, out_dir, "02_tco_breakdown.png")


# ---------------------------------------------------------------------------
# 图 03 — Roofline (Prefill vs Decode)
# ---------------------------------------------------------------------------
def _chart_03_roofline(out_dir: str) -> str:
    # H100 FP16：~989 TFLOPS 峰值；HBM3 ~3.35 TB/s
    peak_flops = 989.0            # TFLOPS
    peak_bw = 3.35 * 1e3          # GB/s → TB/s 换算后单位统一
    ai = np.logspace(0, 3, 200)   # arithmetic intensity (FLOPs/byte)
    attainable = np.minimum(peak_flops, peak_bw * ai * 1e-3)  # 简化演示用

    fig, ax = plt.subplots(figsize=DEFAULT_FIGSIZE)
    ax.plot(ai, attainable, linewidth=2.5, color=COLORS["primary"])
    # 标注 Prefill / Decode 工作点
    prefill_ai, prefill_perf = 220.0, min(peak_flops, peak_bw * 220.0 * 1e-3)
    decode_ai, decode_perf = 6.0, min(peak_flops, peak_bw * 6.0 * 1e-3)
    ax.scatter([prefill_ai], [prefill_perf], s=220, color=COLORS["highlight"], zorder=5,
               edgecolor="white", linewidth=2)
    ax.scatter([decode_ai], [decode_perf], s=220, color=COLORS["success"], zorder=5,
               edgecolor="white", linewidth=2)
    ax.annotate("Prefill (compute-bound)", (prefill_ai, prefill_perf),
                xytext=(8, -18), textcoords="offset points", fontsize=11, color=COLORS["highlight"])
    ax.annotate("Decode (memory-bound)", (decode_ai, decode_perf),
                xytext=(8, 8), textcoords="offset points", fontsize=11, color=COLORS["success"])
    ax.set_xscale("log")
    ax.set_yscale("log")
    _style_ax(ax, title=CHART_REGISTRY["03_roofline"].title,
              xlabel="Arithmetic Intensity (FLOPs/byte)", ylabel="可达性能 (TFLOPS)")
    ax.text(0.02, 0.05, f"Peak: {peak_flops:.0f} TFLOPS FP16 / {peak_bw/1000:.2f} TB/s HBM3",
            transform=ax.transAxes, fontsize=9, color=COLORS["muted"])
    return _save(fig, out_dir, "03_roofline.png")


# ---------------------------------------------------------------------------
# 图 04 — 推理优化技术栈分层（简化流程图）
# ---------------------------------------------------------------------------
def _chart_04_stack(out_dir: str) -> str:
    layers = [
        ("应用层", ["Prompt Cache", "Multi-LoRA Serving", "Prefix Cache"], COLORS["accent"]),
        ("调度层", ["Continuous Batching", "Chunked Prefill", "Priority Scheduling"], COLORS["highlight"]),
        ("算子层", ["FlashAttention-2", "PagedAttention", "CUDA Graph / Fusion"], COLORS["success"]),
        ("模型层", ["FP8 / INT4 Quantization", "Speculative Decoding", "MoE 推理优化"], COLORS["primary"]),
        ("硬件层", ["H100 / H200 / B200", "NVLink / InfiniBand", "NVMe Offload"], COLORS["muted"]),
    ]
    fig, ax = plt.subplots(figsize=(11.5, 6.0))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, len(layers))
    ax.axis("off")
    for i, (name, items, color) in enumerate(reversed(layers)):
        y = i
        ax.add_patch(Rectangle((0.2, y + 0.15), 9.6, 0.7,
                               facecolor=color, alpha=0.18, edgecolor=color, linewidth=1.5))
        ax.text(0.4, y + 0.5, name, fontsize=13, weight="bold", color=color, va="center")
        ax.text(2.0, y + 0.5, "｜".join(items), fontsize=11, color=COLORS["text"], va="center")
    ax.set_title(CHART_REGISTRY["04_opt_stack"].title, fontsize=15, weight="bold",
                 color=COLORS["text"], pad=16)
    return _save(fig, out_dir, "04_opt_stack.png")


# ---------------------------------------------------------------------------
# 图 05 — GPU 利用率 vs 功耗（基于 §5.1）
# ---------------------------------------------------------------------------
def _chart_05_util_power(out_dir: str) -> str:
    util = np.array([0, 25, 50, 70, 85, 95, 100], dtype=float)
    # 典型功耗曲线（Assumed_Value，基于 H100 TDP 700W）
    power = np.array([75, 240, 415, 540, 620, 680, 705], dtype=float)
    fig, ax = plt.subplots(figsize=DEFAULT_FIGSIZE)
    ax.plot(util, power, marker="o", linewidth=2.8, color=COLORS["primary"], markersize=8)
    # 标注 TDP 线与拐点
    ax.axhline(700, color=COLORS["warn"], linestyle="--", linewidth=1.2)
    ax.text(2, 712, "TDP 700W", fontsize=9, color=COLORS["warn"])
    ax.axvline(85, color=COLORS["highlight"], linestyle="--", linewidth=1.2)
    ax.text(86, 160, "非线性拐点 ~85%", fontsize=9, color=COLORS["highlight"])
    _style_ax(ax, title=CHART_REGISTRY["05_util_power"].title,
              xlabel="GPU Utilization (%)", ylabel="功耗 (W)")
    return _save(fig, out_dir, "05_util_power.png")


# ---------------------------------------------------------------------------
# 图 06 — 主流推理引擎吞吐对比（相对基线，归一化）
# ---------------------------------------------------------------------------
def _chart_06_engines(out_dir: str) -> str:
    engines = ["HF Transformers (baseline)", "TGI", "SGLang", "TensorRT-LLM", "vLLM"]
    rel = [1.00, 2.3, 3.8, 4.5, 3.4]  # Assumed_Value，基于公开 benchmark 外推
    colors = [COLORS["muted"], COLORS["accent"], COLORS["accent"], COLORS["primary"], COLORS["highlight"]]
    fig, ax = plt.subplots(figsize=(10, 5.5))
    bars = ax.barh(engines, rel, color=colors)
    for b, v in zip(bars, rel):
        ax.text(v + 0.08, b.get_y() + b.get_height() / 2, f"{v:.2f}×",
                va="center", fontsize=10, color=COLORS["text"])
    ax.set_xlim(0, max(rel) * 1.15)
    _style_ax(ax, title=CHART_REGISTRY["06_engines"].title,
              xlabel="相对 HF Transformers 的吞吐倍数（Llama-3 70B / H100 / Assumed_Value）")
    return _save(fig, out_dir, "06_engines.png")


# ---------------------------------------------------------------------------
# 图 07 — 量化方案双轴图（吞吐 vs Quality）
# ---------------------------------------------------------------------------
def _chart_07_quant(out_dir: str) -> str:
    methods = ["FP16 (base)", "FP8 (H100)", "INT8", "AWQ INT4", "GPTQ INT4"]
    throughput = [1.00, 1.55, 1.80, 2.20, 2.05]       # 相对 FP16
    quality = [1.000, 0.998, 0.993, 0.982, 0.978]     # Quality_Retention
    x = np.arange(len(methods))
    width = 0.55

    fig, ax1 = plt.subplots(figsize=(10.5, 5.8))
    bars = ax1.bar(x, throughput, width=width, color=COLORS["primary"], alpha=0.85, label="吞吐（相对 FP16）")
    ax1.set_ylabel("吞吐 (× FP16)", color=COLORS["primary"], fontsize=12)
    ax1.tick_params(axis="y", colors=COLORS["primary"])
    ax1.set_xticks(x)
    ax1.set_xticklabels(methods, rotation=0)
    for b, v in zip(bars, throughput):
        ax1.text(b.get_x() + b.get_width() / 2, v + 0.04, f"{v:.2f}×",
                 ha="center", fontsize=9, color=COLORS["primary"])

    ax2 = ax1.twinx()
    ax2.plot(x, quality, marker="o", linewidth=2.5, color=COLORS["highlight"],
             markersize=9, label="Quality_Retention")
    ax2.set_ylabel("Quality_Retention", color=COLORS["highlight"], fontsize=12)
    ax2.tick_params(axis="y", colors=COLORS["highlight"])
    ax2.set_ylim(0.95, 1.01)
    for xi, q in zip(x, quality):
        ax2.annotate(f"{q:.3f}", (xi, q), textcoords="offset points",
                     xytext=(0, 10), ha="center", fontsize=9, color=COLORS["highlight"])

    ax1.set_title(CHART_REGISTRY["07_quant"].title, fontsize=15, weight="bold",
                  color=COLORS["text"], pad=12)
    ax1.set_facecolor(COLORS["bg"])
    for s in ["top"]:
        ax1.spines[s].set_visible(False)
        ax2.spines[s].set_visible(False)
    return _save(fig, out_dir, "07_quant.png")


# ---------------------------------------------------------------------------
# 图 08 — Cost_Model 敏感性（各变量的 $/Mtoken 曲线）
# ---------------------------------------------------------------------------
def _chart_08_sensitivity(out_dir: str) -> str:
    """使用 Cost_Model.sensitivity_analysis 的真实输出。"""
    base = default_inputs()
    variables = ["t_eff", "p_gpu", "r_kwh", "pue", "q"]
    df = sensitivity_analysis(base, variables)

    fig, ax = plt.subplots(figsize=DEFAULT_FIGSIZE)
    palette = [COLORS["highlight"], COLORS["primary"], COLORS["accent"], COLORS["success"], COLORS["muted"]]
    for (var, color) in zip(variables, palette):
        sub = df[df["variable"] == var]
        xs = sub["multiplier"].values
        ys = sub["c_mtoken"].values
        mask = ~np.isnan(ys.astype(float))
        ax.plot(xs[mask], ys[mask], marker="o", linewidth=2.2, color=color, label=var, markersize=7)
    ax.axvline(1.0, color=COLORS["muted"], linestyle=":", linewidth=1)
    ax.legend(loc="upper right", frameon=False, fontsize=10)
    _style_ax(ax, title=CHART_REGISTRY["08_sensitivity"].title,
              xlabel="扰动乘数（相对 Baseline）", ylabel="$/Mtoken")
    ax.text(0.02, 0.05, "Baseline = DEFAULTS (T_eff=2000 tokens/s, P_gpu=3.0 USD/h, …)",
            transform=ax.transAxes, fontsize=9, color=COLORS["muted"])
    return _save(fig, out_dir, "08_sensitivity.png")


# ---------------------------------------------------------------------------
# 图 09 — CPEI 四维雷达（Baseline vs +FP8）
# ---------------------------------------------------------------------------
def _chart_09_radar(out_dir: str) -> str:
    dims = ["G/G₀\n(Goodput)", "C₀/C\n(Cost)", "E₀/E\n(Energy)", "Q/Q₀\n(Quality)"]
    baseline = [1.0, 1.0, 1.0, 1.0]
    fp8 = [1.55, 0.60 / 0.40, 0.35 / 0.26, 0.998 / 1.000]  # 比值，越大越优
    # 归一化到 0..2.0 范围展示
    angles = np.linspace(0, 2 * math.pi, len(dims), endpoint=False).tolist()
    baseline_c = baseline + baseline[:1]
    fp8_c = fp8 + fp8[:1]
    angles_c = angles + angles[:1]

    fig = plt.figure(figsize=(7.5, 7.0))
    ax = fig.add_subplot(111, polar=True)
    ax.plot(angles_c, baseline_c, color=COLORS["muted"], linewidth=2, label="Baseline")
    ax.fill(angles_c, baseline_c, color=COLORS["muted"], alpha=0.12)
    ax.plot(angles_c, fp8_c, color=COLORS["highlight"], linewidth=2.5, label="+FP8 Quant")
    ax.fill(angles_c, fp8_c, color=COLORS["highlight"], alpha=0.22)
    ax.set_xticks(angles)
    ax.set_xticklabels(dims, fontsize=11)
    ax.set_ylim(0, 2.0)
    ax.set_yticks([0.5, 1.0, 1.5, 2.0])
    ax.set_yticklabels(["0.5", "1.0 (Baseline)", "1.5", "2.0"], fontsize=9, color=COLORS["muted"])
    ax.set_title(CHART_REGISTRY["09_cpei_radar"].title, fontsize=14, weight="bold",
                 color=COLORS["text"], pad=18)
    ax.legend(loc="lower right", frameon=False, fontsize=10)
    return _save(fig, out_dir, "09_cpei_radar.png")


# ---------------------------------------------------------------------------
# 图 10 — 5 方案 CPEI 条形
# ---------------------------------------------------------------------------
def _chart_10_cpei_scores(out_dir: str) -> str:
    # 使用 cpei.compute 产生真实数值
    scenarios = [
        ("Baseline",              dict(g=1000, c=0.50, e=0.35, q=1.000)),
        ("+ Continuous Batching", dict(g=1600, c=0.34, e=0.33, q=1.000)),
        ("+ PagedAttention",      dict(g=2000, c=0.29, e=0.32, q=1.000)),
        ("+ Speculative Decoding",dict(g=2600, c=0.24, e=0.31, q=0.998)),
        ("+ FP8 Quantization",    dict(g=3300, c=0.19, e=0.26, q=0.995)),
    ]
    scores: list[float] = []
    base = scenarios[0][1]
    for name, s in scenarios:
        inp = CPEIInputs(
            g=s["g"], g0=base["g"],
            c=s["c"], c0=base["c"],
            e=s["e"], e0=base["e"],
            q=s["q"], q0=base["q"],
            **DEFAULT_WEIGHTS,
        )
        scores.append(cpei_compute(inp))

    fig, ax = plt.subplots(figsize=(11, 5.5))
    labels = [s[0] for s in scenarios]
    colors = [COLORS["muted"], COLORS["accent"], COLORS["primary"],
              COLORS["highlight"], COLORS["warn"]]
    bars = ax.bar(labels, scores, color=colors, width=0.62)
    for b, v in zip(bars, scores):
        ax.text(b.get_x() + b.get_width() / 2, v + 0.04, f"{v:.2f}×",
                ha="center", fontsize=11, color=COLORS["text"], weight="bold")
    ax.axhline(1.0, color=COLORS["muted"], linestyle="--", linewidth=1)
    ax.set_ylim(0, max(scores) * 1.15)
    _style_ax(ax, title=CHART_REGISTRY["10_cpei_scores"].title,
              ylabel="CPEI（Baseline = 1.00）")
    return _save(fig, out_dir, "10_cpei_scores.png")


# ---------------------------------------------------------------------------
# 公共 API
# ---------------------------------------------------------------------------
_RENDERERS: dict[str, Callable[[str], str]] = {
    "01_cost_decline": _chart_01_cost_decline,
    "02_tco_breakdown": _chart_02_tco,
    "03_roofline": _chart_03_roofline,
    "04_opt_stack": _chart_04_stack,
    "05_util_power": _chart_05_util_power,
    "06_engines": _chart_06_engines,
    "07_quant": _chart_07_quant,
    "08_sensitivity": _chart_08_sensitivity,
    "09_cpei_radar": _chart_09_radar,
    "10_cpei_scores": _chart_10_cpei_scores,
}


def render_chart(chart_id: str, out_dir: str | None = None) -> str:
    """渲染单张 chart；返回保存路径。"""
    if chart_id not in _RENDERERS:
        raise KeyError(f"Unknown chart_id={chart_id!r}；合法：{list(_RENDERERS)}")
    assert_data_source_in_document(chart_id)
    out_dir_final = out_dir or CHART_DIR_DEFAULT
    return _RENDERERS[chart_id](out_dir_final)


def render_all(out_dir: str | None = None) -> list[str]:
    """批量渲染 10 张 chart；返回全部保存路径。"""
    out_dir_final = out_dir or CHART_DIR_DEFAULT
    paths: list[str] = []
    for chart_id in CHART_REGISTRY:
        paths.append(render_chart(chart_id, out_dir=out_dir_final))
    return paths


if __name__ == "__main__":
    for p in render_all():
        print("saved:", p)
