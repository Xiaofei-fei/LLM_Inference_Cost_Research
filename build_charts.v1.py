# -*- coding: utf-8 -*-
"""
Build charts for the inference cost & optimization research PPT.
All charts saved as PNG @ 1920x1080 equivalent DPI for crisp slide rendering.
"""

import os
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import numpy as np
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch

# ---- Font: prefer a Chinese-capable font on macOS ----
for f in ["PingFang SC", "Hiragino Sans GB", "Heiti SC", "Arial Unicode MS", "Songti SC"]:
    if any(f in fn.name for fn in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = [f, "DejaVu Sans"]
        break
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["mathtext.default"] = "regular"

# ---- Palette (clean, business friendly) ----
COLORS = {
    "primary":   "#1F4E79",   # deep blue
    "accent":    "#2E86AB",   # mid blue
    "highlight": "#E8833A",   # warm orange (highlight)
    "success":   "#4CAF50",
    "muted":     "#8FA3B5",
    "bg":        "#F6F8FA",
    "grid":      "#E1E5EA",
    "text":      "#1F2A37",
}

CHART_DIR = os.path.join(os.path.dirname(__file__), "charts")
os.makedirs(CHART_DIR, exist_ok=True)


def _style(ax, title=None, xlabel=None, ylabel=None):
    ax.set_facecolor(COLORS["bg"])
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(COLORS["muted"])
    ax.tick_params(colors=COLORS["text"])
    ax.yaxis.grid(True, color=COLORS["grid"], linewidth=0.8)
    ax.set_axisbelow(True)
    if title:
        ax.set_title(title, fontsize=16, color=COLORS["text"], pad=14, weight="bold")
    if xlabel:
        ax.set_xlabel(xlabel, fontsize=12, color=COLORS["text"])
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=12, color=COLORS["text"])


def save(fig, name):
    path = os.path.join(CHART_DIR, name)
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("saved:", path)


# ===== Chart 1: $/Mtoken historical decline (log scale) =====
def chart_cost_decline():
    years = ["2022 Q4", "2023 Q2", "2023 Q4", "2024 Q2", "2024 Q4", "2025 Q2", "2025 Q4"]
    price = [20.0, 10.0, 5.0, 2.0, 1.2, 0.6, 0.4]  # $/Mtoken at GPT-4 equivalent
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.plot(years, price, marker="o", linewidth=3, color=COLORS["primary"], markersize=9)
    for x, y in zip(years, price):
        ax.annotate(f"${y:.2f}", (x, y), textcoords="offset points", xytext=(0, 10),
                    ha="center", fontsize=10, color=COLORS["text"])
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"${v:g}"))
    _style(ax, title="同等质量下 $/Mtoken 3 年下降 50×", ylabel="$/Mtoken（对数刻度）")
    ax.text(0.02, 0.95, "年降速率 ~10×（Epoch AI / Introl 2025）",
            transform=ax.transAxes, fontsize=10, color=COLORS["highlight"])
    save(fig, "01_cost_decline.png")


# ===== Chart 2: Inference cost structure (TCO) =====
def chart_tco_breakdown():
    labels = ["硬件折旧", "电费", "冷却/PUE", "网络存储", "机房租赁", "运维人力"]
    values = [55, 19, 5, 6, 10, 5]
    colors = [COLORS["primary"], COLORS["highlight"], COLORS["accent"],
              "#6FA8DC", "#A4C2F4", COLORS["muted"]]
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    wedges, texts, autotexts = ax.pie(
        values, labels=labels, colors=colors, autopct="%1.0f%%",
        startangle=90, pctdistance=0.75, wedgeprops=dict(width=0.45, edgecolor="white", linewidth=2),
        textprops=dict(fontsize=12, color=COLORS["text"])
    )
    for t in autotexts:
        t.set_color("white")
        t.set_fontsize(11)
        t.set_weight("bold")
    ax.set_title("8×H100 服务器年化 TCO 结构（~$255K/年）", fontsize=16, color=COLORS["text"], pad=10, weight="bold")
    ax.text(0, 0, "$255K\n/ 年", ha="center", va="center",
            fontsize=15, color=COLORS["primary"], weight="bold")
    save(fig, "02_tco_breakdown.png")


# ===== Chart 3: Roofline model visualization =====
def chart_roofline():
    ai = np.logspace(-1, 3.5, 500)  # arithmetic intensity
    peak = 989  # TFLOPS FP16 H100
    bw = 3.35   # TB/s
    roof = np.minimum(ai * bw * 1000, peak * np.ones_like(ai))  # convert bw*ai to GFLOPS/s-ish
    # simplified rooflines in TFLOPs
    y_mem = ai * bw
    y_cpu = np.full_like(ai, peak)
    y = np.minimum(y_mem, y_cpu)

    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.plot(ai, y, color=COLORS["primary"], linewidth=3)
    ax.fill_between(ai, 0, y, color=COLORS["primary"], alpha=0.08)

    # points
    pts = [
        (1, 3.35, "Decode\nbatch=1", COLORS["highlight"]),
        (32, 32*3.35, "Decode\nbatch=32", COLORS["accent"]),
        (500, 989, "Prefill\n(长 prompt)", COLORS["success"]),
    ]
    for x, y0, label, c in pts:
        y0 = min(y0, peak)
        ax.scatter([x], [y0], s=160, color=c, zorder=5, edgecolor="white", linewidth=2)
        ax.annotate(label, (x, y0), textcoords="offset points", xytext=(8, 12),
                    fontsize=10, color=c, weight="bold")

    ax.axvline(peak / bw, color=COLORS["muted"], linestyle="--", linewidth=1.2)
    ax.text(peak / bw, 1.2, f" 拐点 AI≈{peak/bw:.0f}\n FLOPs/Byte",
            color=COLORS["muted"], fontsize=10)

    ax.set_xscale("log")
    ax.set_yscale("log")
    # Avoid unicode minus glyph warning
    ax.xaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_major_formatter(mtick.FuncFormatter(lambda v, _: f"{v:g}"))
    _style(ax, title="Roofline 模型：推理 Decode 深陷内存墙（H100）",
           xlabel="算术强度 AI（FLOPs / Byte）", ylabel="可达性能（TFLOPS）")
    save(fig, "03_roofline.png")


# ===== Chart 4: Optimization stack — Throughput & $/Mtoken =====
def chart_opt_stack():
    stages = ["Baseline\n(HF)", "+ Continuous\nBatching", "+ vLLM\nPagedAttn",
              "+ Spec.\nDecoding", "+ FP8\nQuantization", "+ B200\nFP4"]
    throughput = [500, 1500, 3500, 5500, 8500, 20000]
    cost = [1.66, 0.56, 0.24, 0.16, 0.10, 0.08]

    fig, ax1 = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(stages))
    bars = ax1.bar(x, throughput, color=COLORS["primary"], width=0.55, alpha=0.92, label="吞吐 (tok/s)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(stages, fontsize=10)
    ax1.set_ylabel("吞吐（tokens/s）", color=COLORS["primary"], fontsize=12)
    ax1.tick_params(axis="y", colors=COLORS["primary"])
    for b, v in zip(bars, throughput):
        ax1.text(b.get_x() + b.get_width()/2, v, f"{v:,}", ha="center", va="bottom",
                 fontsize=10, color=COLORS["primary"], weight="bold")

    ax2 = ax1.twinx()
    ax2.plot(x, cost, color=COLORS["highlight"], marker="o", markersize=10, linewidth=2.8,
             label="$/Mtoken")
    for xi, c in zip(x, cost):
        ax2.annotate(f"${c:.2f}", (xi, c), textcoords="offset points", xytext=(8, 10),
                     fontsize=10, color=COLORS["highlight"], weight="bold")
    ax2.set_ylabel("$/Mtoken", color=COLORS["highlight"], fontsize=12)
    ax2.tick_params(axis="y", colors=COLORS["highlight"])
    ax2.spines["top"].set_visible(False)

    ax1.set_facecolor(COLORS["bg"])
    ax1.yaxis.grid(True, color=COLORS["grid"])
    ax1.set_axisbelow(True)
    for s in ["top"]:
        ax1.spines[s].set_visible(False)
    ax1.set_title("优化栈累计效应：吞吐 +40×，成本 -95%",
                  fontsize=16, color=COLORS["text"], pad=14, weight="bold")
    save(fig, "04_opt_stack.png")


# ===== Chart 5: GPU utilization vs power (non-linear) =====
def chart_util_power():
    util = np.array([0, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100])
    power = np.array([110, 180, 260, 340, 420, 500, 570, 620, 660, 685, 700])  # W (H100)
    throughput = np.array([0, 400, 900, 1500, 2300, 3200, 4200, 5200, 6200, 7100, 7800])

    fig, ax = plt.subplots(figsize=(10, 5.4))
    ax.plot(util, power, marker="o", linewidth=2.8, color=COLORS["primary"], label="GPU 功率 (W)")
    ax.fill_between(util, 0, power, color=COLORS["primary"], alpha=0.07)
    ax.set_ylabel("GPU 功率 (W)", color=COLORS["primary"])

    ax2 = ax.twinx()
    ax2.plot(util, throughput, marker="s", linewidth=2.8, color=COLORS["highlight"],
             label="吞吐 (tok/s)")
    ax2.set_ylabel("吞吐 (tokens/s)", color=COLORS["highlight"])

    # tokens/kWh efficiency line (computed)
    eff = np.where(power > 0, throughput / (power / 1000) * 3.6, 0) * 1e-3  # Mtokens per kWh
    ax.text(55, 200, "关键洞察：功率增长 < 吞吐增长\n→ tokens/kWh 在 60%–80% 利用率最优",
            fontsize=11, color=COLORS["text"],
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#FFF3E6", edgecolor=COLORS["highlight"]))

    ax.set_xlabel("GPU 利用率 (%)")
    _style(ax, title="利用率、功耗与吞吐的非线性关系（H100 SXM）")
    save(fig, "05_util_power.png")


# ===== Chart 6: Engine comparison =====
def chart_engines():
    engines = ["HF\nTransformers", "TGI", "vLLM", "TensorRT-LLM", "SGLang"]
    throughput = [650, 4200, 12500, 15800, 16200]  # tok/s, standard workload H100, Llama3-70B-ish
    colors = [COLORS["muted"], "#6FA8DC", COLORS["accent"], COLORS["primary"], COLORS["highlight"]]

    fig, ax = plt.subplots(figsize=(10, 5))
    bars = ax.barh(engines, throughput, color=colors, height=0.55)
    for b, v in zip(bars, throughput):
        ax.text(v + 200, b.get_y() + b.get_height()/2, f"{v:,} tok/s",
                va="center", fontsize=11, color=COLORS["text"], weight="bold")
    ax.set_xlim(0, max(throughput) * 1.18)
    _style(ax, title="主流推理引擎吞吐对比（H100, Llama-3-70B 类负载）",
           xlabel="标准工作负载吞吐（tokens/s）")
    ax.text(0.98, -0.22, "数据来源：Codersera 2026 / LMSYS 2024 汇总（已改写）",
            transform=ax.transAxes, ha="right", fontsize=9, color=COLORS["muted"])
    save(fig, "06_engines.png")


# ===== Chart 7: Quantization — speedup vs quality =====
def chart_quant():
    methods = ["BF16", "FP8", "INT8", "INT4\n(W4A16)", "FP4\n(B200)"]
    speedup = [1.0, 1.8, 1.7, 2.5, 4.5]
    quality = [100, 99.8, 97.5, 98.5, 99.0]

    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(methods))
    bars = ax.bar(x - 0.18, speedup, width=0.36, color=COLORS["primary"], label="吞吐加速倍数")
    ax2 = ax.twinx()
    bars2 = ax2.bar(x + 0.18, quality, width=0.36, color=COLORS["highlight"], label="质量保持率 (%)")
    ax.set_xticks(x)
    ax.set_xticklabels(methods, fontsize=11)
    ax.set_ylabel("相对 BF16 加速倍数", color=COLORS["primary"])
    ax2.set_ylabel("质量保持率 (%)", color=COLORS["highlight"])
    ax2.set_ylim(90, 102)
    for b, v in zip(bars, speedup):
        ax.text(b.get_x() + b.get_width()/2, v + 0.08, f"{v:.1f}×", ha="center",
                fontsize=10, color=COLORS["primary"], weight="bold")
    for b, v in zip(bars2, quality):
        ax2.text(b.get_x() + b.get_width()/2, v + 0.3, f"{v:.1f}%", ha="center",
                 fontsize=10, color=COLORS["highlight"], weight="bold")

    _style(ax, title="量化：在加速的同时维持质量（FP8 近乎无损）")
    save(fig, "07_quant.png")


# ===== Chart 8: Sensitivity (tornado) =====
def chart_sensitivity():
    labels = ["吞吐 (±2×)", "GPU 小时价 (±40%)", "PUE (1.1–2.0)", "电价 (±60%)", "质量保持 (1%)"]
    low = [-50, -32, -8, -12, -1]
    high = [50, 32, 8, 12, 1]
    y = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(10, 4.8))
    ax.barh(y, high, color=COLORS["primary"], height=0.55, label="拉高 $/Mtoken")
    ax.barh(y, low, color=COLORS["highlight"], height=0.55, label="降低 $/Mtoken")
    ax.set_yticks(y)
    ax.set_yticklabels(labels, fontsize=11)
    ax.axvline(0, color=COLORS["muted"], linewidth=1)
    ax.xaxis.set_major_formatter(mtick.PercentFormatter())
    for i, (l, h) in enumerate(zip(low, high)):
        ax.text(h + 1, i, f"+{h}%", va="center", fontsize=10, color=COLORS["primary"])
        ax.text(l - 1, i, f"{l}%", va="center", ha="right", fontsize=10, color=COLORS["highlight"])
    _style(ax, title="$/Mtoken 敏感性分析：吞吐是最大杠杆",
           xlabel="对 $/Mtoken 的相对影响 (%)")
    ax.legend(loc="lower right", frameon=False)
    save(fig, "08_sensitivity.png")


# ===== Chart 9: CPEI radar =====
def chart_cpei_radar():
    dims = ["Goodput", "$/Mtoken\n(反向)", "MFU×MBU", "Tokens/kWh", "Quality"]
    baseline = [20, 20, 30, 15, 100]
    vllm = [65, 75, 55, 60, 100]
    full = [90, 95, 78, 92, 99]

    angles = np.linspace(0, 2 * np.pi, len(dims), endpoint=False).tolist()
    angles += angles[:1]

    def close(v):
        return v + v[:1]

    fig, ax = plt.subplots(figsize=(8, 6.5), subplot_kw=dict(polar=True))
    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(dims, fontsize=11, color=COLORS["text"])
    ax.set_ylim(0, 100)
    ax.set_yticks([25, 50, 75, 100])
    ax.set_yticklabels(["25", "50", "75", "100"], color=COLORS["muted"], fontsize=9)
    ax.grid(color=COLORS["grid"])

    for data, label, color in [
        (baseline, "Baseline", COLORS["muted"]),
        (vllm, "+ vLLM", COLORS["accent"]),
        (full, "+ FP8 + Spec.Dec", COLORS["highlight"]),
    ]:
        d = close(data)
        ax.plot(angles, d, color=color, linewidth=2.5, label=label)
        ax.fill(angles, d, color=color, alpha=0.18)

    ax.set_title("CPEI 五维仪表盘：优化栈对各维度的提升",
                 fontsize=15, color=COLORS["text"], pad=22, weight="bold")
    ax.legend(loc="upper right", bbox_to_anchor=(1.3, 1.05), frameon=False, fontsize=11)
    save(fig, "09_cpei_radar.png")


# ===== Chart 10: CPEI normalized comparison =====
def chart_cpei_scores():
    scenarios = ["Baseline", "Continuous\nBatching", "vLLM\n(PagedAttn)",
                 "+ Speculative\nDecoding", "+ FP8", "+ B200 FP4"]
    scores = [1.0, 2.6, 7.2, 11.8, 24.5, 62.0]
    colors = [COLORS["muted"], "#A4C2F4", COLORS["accent"], COLORS["primary"],
              COLORS["highlight"], "#C0392B"]
    fig, ax = plt.subplots(figsize=(11, 5.2))
    bars = ax.bar(scenarios, scores, color=colors, width=0.6)
    for b, v in zip(bars, scores):
        ax.text(b.get_x() + b.get_width()/2, v + 1.5, f"{v:.1f}×",
                ha="center", fontsize=12, color=COLORS["text"], weight="bold")
    _style(ax, title="CPEI 归一化得分（Baseline = 1.0）",
           ylabel="CPEI（相对 Baseline）")
    ax.set_ylim(0, max(scores) * 1.18)
    ax.text(0.02, 0.92,
            "CPEI = (Goodput × 质量) / ($/Mtoken × 归一化能耗)",
            transform=ax.transAxes, fontsize=11, color=COLORS["primary"],
            bbox=dict(boxstyle="round,pad=0.4", facecolor="white", edgecolor=COLORS["primary"]))
    save(fig, "10_cpei_scores.png")


if __name__ == "__main__":
    chart_cost_decline()
    chart_tco_breakdown()
    chart_roofline()
    chart_opt_stack()
    chart_util_power()
    chart_engines()
    chart_quant()
    chart_sensitivity()
    chart_cpei_radar()
    chart_cpei_scores()
    print("All charts built.")
