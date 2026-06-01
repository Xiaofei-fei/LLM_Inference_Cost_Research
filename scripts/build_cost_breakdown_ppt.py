"""build_cost_breakdown_ppt.py — 生成《推理成本四因素拆解》汇报 PPT

本脚本不依赖 llm_cost 包，专为这份深挖型汇报独立输出。产物:
    /Users/xiaoffy/Desktop/AI Product/LLM_Inference_Cost_Research/推理成本四因素拆解-汇报.pptx

视觉与正主 PPT (llm_cost.deck) 保持一致: 主色 / 字号 / 16:9。
"""

from __future__ import annotations

import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

COLOR_PRIMARY = RGBColor(0x1F, 0x4E, 0x79)
COLOR_ACCENT = RGBColor(0x2E, 0x86, 0xAB)
COLOR_HIGHLIGHT = RGBColor(0xE8, 0x83, 0x3A)
COLOR_MUTED = RGBColor(0x8F, 0xA3, 0xB5)
COLOR_TEXT = RGBColor(0x1F, 0x2A, 0x37)
COLOR_WHITE = RGBColor(0xFF, 0xFF, 0xFF)
COLOR_BG = RGBColor(0xF6, 0xF8, 0xFA)
COLOR_SUCCESS = RGBColor(0x2E, 0x7D, 0x32)
COLOR_WARN = RGBColor(0xC0, 0x39, 0x2B)

FONT_CN = "Microsoft YaHei"


def add_text(slide, left, top, w, h, text, *, size=20, bold=False,
             color=COLOR_TEXT, align=PP_ALIGN.LEFT):
    tx = slide.shapes.add_textbox(left, top, w, h)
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
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.name = FONT_CN
    run.font.color.rgb = color
    return tx


def add_rect(slide, left, top, w, h, fill, line=None):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line
    return shape


def add_header(slide, title, sub=None):
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(0.08), COLOR_PRIMARY)
    add_text(slide, Inches(0.5), Inches(0.22), Inches(12.5), Inches(0.7),
             title, size=26, bold=True, color=COLOR_PRIMARY)
    if sub:
        add_text(slide, Inches(0.5), Inches(0.75), Inches(12.5), Inches(0.4),
                 sub, size=14, color=COLOR_MUTED)


def add_footer(slide, page, total):
    add_text(slide, Inches(11.0), Inches(7.05), Inches(2.0), Inches(0.3),
             f"{page} / {total}", size=12, color=COLOR_MUTED, align=PP_ALIGN.RIGHT)
    add_text(slide, Inches(0.5), Inches(7.05), Inches(10.0), Inches(0.3),
             "推理成本四因素拆解 · 引用与行业做法", size=12, color=COLOR_MUTED)


def add_render_table(slide, headers, rows, left, top, col_widths,
                     row_h=Inches(0.35), header_bg=COLOR_PRIMARY, zebra=True,
                     font_pt=13):
    x = left
    for h, w in zip(headers, col_widths):
        add_rect(slide, x, top, w, row_h, header_bg)
        add_text(slide, x + Inches(0.08), top + Inches(0.02), w - Inches(0.15),
                 row_h, h, size=font_pt, bold=True, color=COLOR_WHITE,
                 align=PP_ALIGN.CENTER)
        x += w
    y = top + row_h
    for i, row in enumerate(rows):
        bg = COLOR_BG if (zebra and i % 2 == 0) else COLOR_WHITE
        x = left
        for cell, w in zip(row, col_widths):
            add_rect(slide, x, y, w, row_h, bg, line=COLOR_MUTED)
            add_text(slide, x + Inches(0.08), y + Inches(0.02), w - Inches(0.15),
                     row_h, str(cell), size=font_pt, color=COLOR_TEXT,
                     align=PP_ALIGN.LEFT)
            x += w
        y += row_h


def build_presentation():
    pres = Presentation()
    pres.slide_width = SLIDE_W
    pres.slide_height = SLIDE_H
    layout = pres.slide_layouts[6]  # blank
    total = 12

    # Slide 1 — Cover
    s = pres.slides.add_slide(layout)
    add_rect(s, Inches(0), Inches(0), SLIDE_W, SLIDE_H, COLOR_PRIMARY)
    add_rect(s, Inches(0), Inches(5.5), SLIDE_W, Inches(2.0), COLOR_ACCENT)
    add_text(s, Inches(0.6), Inches(0.5), Inches(6), Inches(0.4),
             "深度拆解 · Deep Dive", size=16, color=COLOR_WHITE)
    add_text(s, Inches(0.6), Inches(1.8), Inches(12), Inches(1.5),
             "推理成本 = 硬件 + 电力 + 能耗 + 冗余",
             size=38, bold=True, color=COLOR_WHITE)
    add_text(s, Inches(0.6), Inches(3.2), Inches(12), Inches(0.7),
             "四因素与推理成本的量化关系 + 行业是否通用",
             size=22, color=COLOR_WHITE)
    add_text(s, Inches(0.6), Inches(6.0), Inches(12), Inches(0.5),
             "引用来源：arXiv · Epoch AI · SemiAnalysis · Spheron · DataBank · Uptime Institute",
             size=14, color=COLOR_WHITE)

    # Slide 2 — 一句话回答
    s = pres.slides.add_slide(layout)
    add_header(s, "这套拆解是行业通用做法吗？", "结论先行")
    # 大字结论
    add_rect(s, Inches(0.7), Inches(1.3), Inches(11.9), Inches(1.4),
             COLOR_BG, line=COLOR_PRIMARY)
    add_text(s, Inches(0.9), Inches(1.55), Inches(11.5), Inches(1.0),
             "✅ 是。这是数据中心 TCO 的标准口径，仅术语有差异。",
             size=26, bold=True, color=COLOR_PRIMARY, align=PP_ALIGN.LEFT)
    add_text(s, Inches(0.7), Inches(3.0), Inches(12), Inches(0.5),
             "行业文献给出的核心公式族：",
             size=18, bold=True, color=COLOR_TEXT)
    # 公式框
    add_rect(s, Inches(0.7), Inches(3.55), Inches(11.9), Inches(1.0),
             COLOR_WHITE, line=COLOR_ACCENT)
    add_text(s, Inches(0.9), Inches(3.75), Inches(11.5), Inches(0.6),
             "TCO = CapEx (硬件折旧) + OpEx (电力 × PUE) + 可靠性 & 运维溢价",
             size=20, bold=True, color=COLOR_ACCENT, align=PP_ALIGN.CENTER)
    # 对照
    add_text(s, Inches(0.7), Inches(4.9), Inches(12), Inches(0.5),
             "本研究的四因素 ↔ 行业标准口径映射：",
             size=16, bold=True, color=COLOR_TEXT)
    add_render_table(s,
                     ["本研究用词", "行业标准口径", "对应文献"],
                     [
                         ["硬件", "CapEx · GPU + 服务器 + 网络折旧", "Introl / Disintermediate"],
                         ["电力", "OpEx · IT 电功耗 × 电价", "Spheron / DataBank"],
                         ["能耗", "Energy-per-Token · PUE 含制冷", "arXiv Energy-per-Token"],
                         ["冗余", "Reliability & Utilization 折扣", "arXiv TCO with FP8"],
                     ],
                     Inches(0.7), Inches(5.5),
                     [Inches(2.5), Inches(4.5), Inches(4.9)],
                     row_h=Inches(0.32), font_pt=13)
    add_footer(s, 2, total)

    # Slide 3 — 总览图：四因素占比
    s = pres.slides.add_slide(layout)
    add_header(s, "四因素在 Self_Host 8×H100 上的典型占比", "行业参考值 · 非单一来源")
    # 大占比图（用色块模拟）
    left_box = Inches(0.6)
    top_box = Inches(1.4)
    total_w = Inches(12.1)
    height = Inches(1.8)
    # 四段颜色条
    ratios = [("硬件 (CapEx)", 0.50, COLOR_PRIMARY),
              ("电力 + PUE", 0.22, COLOR_HIGHLIGHT),
              ("运维 · 散热 · 网络", 0.16, COLOR_ACCENT),
              ("冗余 · 容灾 · 空闲", 0.12, COLOR_MUTED)]
    cur = left_box
    for name, r, c in ratios:
        w = Inches(12.1 * r)
        add_rect(s, cur, top_box, w, height, c)
        add_text(s, cur + Inches(0.1), top_box + Inches(0.3), w - Inches(0.2),
                 Inches(0.5), f"{int(r*100)}%",
                 size=28, bold=True, color=COLOR_WHITE)
        add_text(s, cur + Inches(0.1), top_box + Inches(1.0), w - Inches(0.2),
                 Inches(0.7), name, size=14, bold=True, color=COLOR_WHITE)
        cur = cur + w
    # 引用
    add_text(s, Inches(0.6), Inches(3.6), Inches(12), Inches(0.5),
             "量级与区间（行业文献给出的典型区间，并非精确单值）：",
             size=16, bold=True, color=COLOR_TEXT)
    add_render_table(s,
                     ["因素", "区间", "典型值 (8×H100)", "来源"],
                     [
                         ["硬件 CapEx", "40–60%", "48–52%", "Introl (2025)"],
                         ["电力 + PUE", "15–30%", "18–22%", "Spheron (2026) / DataBank (2026)"],
                         ["运维 / 散热 / 网络", "10–20%", "12–16%", "Disintermediate 10MW Model"],
                         ["冗余 / 空闲 / 容灾", "10–30%", "10–12%", "arXiv TCO with FP8 (2025)"],
                     ],
                     Inches(0.6), Inches(4.1),
                     [Inches(3.0), Inches(1.8), Inches(3.0), Inches(4.1)],
                     row_h=Inches(0.34), font_pt=13)
    add_text(s, Inches(0.6), Inches(6.3), Inches(12), Inches(0.4),
             "⚠️ 区间而非单值：不同集群规模 / 地区电价 / PUE / 折旧周期差异显著",
             size=13, color=COLOR_HIGHLIGHT)
    add_footer(s, 3, total)

    # Slide 4 — 因素 1: 硬件
    s = pres.slides.add_slide(layout)
    add_header(s, "① 硬件（CapEx） · 推理成本的最大分子",
               "占总成本 40%–60%；直接进入 Cost_Model 的 P_gpu 变量")
    # 左：公式
    add_rect(s, Inches(0.6), Inches(1.4), Inches(6.0), Inches(3.0),
             COLOR_BG, line=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(1.6), Inches(5.6), Inches(0.5),
             "本框架的公式口径", size=16, bold=True, color=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(2.1), Inches(5.6), Inches(0.5),
             "P_gpu = CapEx_GPU / (折旧年限 × 8760)",
             size=18, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(2.7), Inches(5.6), Inches(0.5),
             "C_Mtoken ∝ P_gpu / T_eff",
             size=18, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(3.4), Inches(5.6), Inches(0.9),
             "敏感性：弹性 ≈ +0.97\n(P_gpu 涨 10% → $/Mtoken 涨 9.7%)",
             size=14, color=COLOR_HIGHLIGHT)
    # 右：行业数据
    add_text(s, Inches(7.0), Inches(1.4), Inches(5.9), Inches(0.5),
             "行业数据参考", size=16, bold=True, color=COLOR_PRIMARY)
    add_render_table(s,
                     ["项", "量级", "来源"],
                     [
                         ["H100 单卡零售", "$30K–$40K", "Introl GPU TCO Model"],
                         ["8-GPU 服务器 (裸机)", "$240K–$320K", "infra-economics.com"],
                         ["10MW 集群 (~64K GPU 等效)", "$64M–$80M", "Disintermediate"],
                         ["折旧年限 (云商)", "3–5 年 (常见 4)", "SemiAnalysis / AWS 财报"],
                         ["$3M GPU → 5 年 TCO", "$15.7M (165% 溢价)", "Introl (2025)"],
                     ],
                     Inches(7.0), Inches(1.9),
                     [Inches(2.6), Inches(1.8), Inches(1.5)],
                     row_h=Inches(0.34), font_pt=12)
    add_text(s, Inches(7.0), Inches(4.2), Inches(5.9), Inches(0.5),
             "关键洞察（Introl 2025）", size=16, bold=True, color=COLOR_ACCENT)
    add_text(s, Inches(7.0), Inches(4.7), Inches(5.9), Inches(2.0),
             "· 硬件本身只是 CapEx 的『冰山一角』\n"
             "· 5 年累计 TCO = 硬件价 × ~5.2x\n"
             "· 电力+冷却+人力合计 ~165% 溢价\n"
             "· 与云 vs 自建对比必须用 5 年窗口",
             size=14, color=COLOR_TEXT)
    add_footer(s, 4, total)

    # Slide 5 — 因素 2: 电力
    s = pres.slides.add_slide(layout)
    add_header(s, "② 电力 · 地域差异带来最大的成本不确定性",
               "占总成本 15%–30%；公式中 R_kWh × PUE 两个乘数")
    # 左：公式 + Cost_Model
    add_rect(s, Inches(0.6), Inches(1.4), Inches(6.0), Inches(3.0),
             COLOR_BG, line=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(1.6), Inches(5.6), Inches(0.5),
             "本框架的公式口径", size=16, bold=True, color=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(2.1), Inches(5.6), Inches(0.6),
             "C_elec,token = P_it × R_kWh × PUE / (T_eff × 3600)",
             size=16, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(2.9), Inches(5.6), Inches(1.5),
             "· P_it：服务器电功耗（kW）\n"
             "· R_kWh：工业电价（USD/kWh）\n"
             "· PUE：数据中心电能利用效率（>=1.0）",
             size=14, color=COLOR_TEXT)
    # 右：地域差
    add_text(s, Inches(7.0), Inches(1.4), Inches(5.9), Inches(0.5),
             "Spheron 2026 报告：同样 1MW 集群月电费",
             size=16, bold=True, color=COLOR_PRIMARY)
    add_render_table(s,
                     ["地区 / 类型", "月电费", "R_kWh 区间"],
                     [
                         ["美国低电价 (ID/WA/TX)", "$50,800", "0.04–0.06"],
                         ["美国中位 (AZ/VA)", "$120,000", "0.10–0.13"],
                         ["加州 / 纽约", "$240,000", "0.18–0.22"],
                         ["欧洲旺季 / 新加坡", "$317,500", "0.25–0.32"],
                     ],
                     Inches(7.0), Inches(1.9),
                     [Inches(3.0), Inches(1.5), Inches(1.4)],
                     row_h=Inches(0.34), font_pt=12)
    add_text(s, Inches(7.0), Inches(3.7), Inches(5.9), Inches(0.5),
             "⚠️ 同样硬件，电费差 6.3×",
             size=16, bold=True, color=COLOR_WARN)
    add_text(s, Inches(7.0), Inches(4.2), Inches(5.9), Inches(2.5),
             "→ R_kWh 弹性虽小（0.028）\n"
             "   但绝对差异跨一个数量级\n"
             "→ 选址决定生死\n"
             "→ 每季度刷新 R_kWh 到 Cost_Model",
             size=14, color=COLOR_TEXT)
    add_footer(s, 5, total)

    # Slide 6 — 因素 3: 能耗 (Energy-per-Token + PUE)
    s = pres.slides.add_slide(layout)
    add_header(s, "③ 能耗 · 学术界近两年的主流评价口径",
               "不是功耗 (W)，而是 J/token；PUE 把制冷纳入此项")
    # 左：公式
    add_rect(s, Inches(0.6), Inches(1.4), Inches(6.0), Inches(3.2),
             COLOR_BG, line=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(1.6), Inches(5.6), Inches(0.5),
             "Energy-per-Token 公式", size=16, bold=True, color=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(2.1), Inches(5.6), Inches(0.6),
             "E_token = P_it × 1000 / T_eff",
             size=20, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(2.8), Inches(5.6), Inches(0.5),
             "单位：J/token",
             size=14, color=COLOR_MUTED)
    add_text(s, Inches(0.8), Inches(3.2), Inches(5.6), Inches(0.5),
             "DEFAULTS: 0.7kW × 1000 / 2000 = 0.35 J/token",
             size=14, color=COLOR_HIGHLIGHT)
    add_text(s, Inches(0.8), Inches(3.7), Inches(5.6), Inches(1.0),
             "→ 把能耗纳入『每产出一单位 token』口径\n"
             "→ 避免『功耗 ↑ = 成本 ↑』的误判",
             size=14, color=COLOR_TEXT)
    # 右：学术支撑
    add_text(s, Inches(7.0), Inches(1.4), Inches(5.9), Inches(0.5),
             "学术文献（2024–2025）", size=16, bold=True, color=COLOR_PRIMARY)
    add_render_table(s,
                     ["论文", "贡献"],
                     [
                         ["Advocating Energy-per-Token (arXiv 2603.20224)",
                          "首次把 J/token 提为 LLM 推理标准指标"],
                         ["How Hungry is AI? (arXiv 2505.09598)",
                          "把能耗、水、碳按地区建模"],
                         ["Profiling Energy Use (arXiv 2407.16893)",
                          "vLLM / TGI 跨引擎能耗实测"],
                         ["Energy-Performance Tradeoffs\n(arXiv 2501.08219)",
                          "DVFS 降频 42% 能耗 / 仅 1–6% 延迟增"],
                         ["Uptime Institute 2024",
                          "全球 PUE 中位 1.56；前 25% < 1.40"],
                     ],
                     Inches(7.0), Inches(1.9),
                     [Inches(3.0), Inches(2.9)],
                     row_h=Inches(0.52), font_pt=11)
    add_footer(s, 6, total)

    # Slide 7 — 因素 4: 冗余
    s = pres.slides.add_slide(layout)
    add_header(s, "④ 冗余 · 最容易被忽略、但 arXiv 已给公式的项",
               "占总成本 10%–30%；C_eff = C_Mtoken / U_effective 把它显式化")
    # 左：公式
    add_rect(s, Inches(0.6), Inches(1.4), Inches(6.0), Inches(3.5),
             COLOR_BG, line=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(1.6), Inches(5.6), Inches(0.5),
             "本框架的公式口径 (2.2.5)", size=16, bold=True, color=COLOR_PRIMARY)
    add_text(s, Inches(0.8), Inches(2.1), Inches(5.6), Inches(0.6),
             "U_effective = U_gpu × S_SLO × Q",
             size=18, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(2.7), Inches(5.6), Inches(0.6),
             "C_eff = C_Mtoken / U_effective",
             size=18, bold=True, color=COLOR_TEXT)
    add_text(s, Inches(0.8), Inches(3.4), Inches(5.6), Inches(1.5),
             "三项『冗余』分解：\n"
             "  · 硬件冗余 (N+1, 多 AZ)\n"
             "  · 利用率冗余 (峰谷差 / 空转)\n"
             "  · SLO 冗余 (保 P99 的过度配置)",
             size=14, color=COLOR_TEXT)
    # 右：学术与行业
    add_text(s, Inches(7.0), Inches(1.4), Inches(5.9), Inches(0.5),
             "文献支撑", size=16, bold=True, color=COLOR_PRIMARY)
    add_render_table(s,
                     ["来源", "要点"],
                     [
                         ["arXiv 2502.01070\n(TCO with FP8)",
                          "显式把 TCO = CapEx + OpEx + 可靠性溢价"],
                         ["arXiv 2501.08219\n(DVFS Tradeoffs)",
                          "Decode 阶段占推理 77–91%，但对功耗不敏感 → 利用率冗余真实存在"],
                         ["Introl 5-Year Model",
                          "冗余 + 人力合计让硬件 TCO ×5.2"],
                         ["DataBank 2026",
                          "CoLo vs Public Cloud TCO 差异主因就是冗余口径"],
                     ],
                     Inches(7.0), Inches(1.9),
                     [Inches(2.5), Inches(3.4)],
                     row_h=Inches(0.55), font_pt=11)
    add_text(s, Inches(0.6), Inches(5.1), Inches(12.2), Inches(1.5),
             "💡 关键推论：低利用率空转功耗造成严重成本浪费\n"
             "   → 20% 利用率空转下 E_token 比 70% 高 2–3× (§5.4)\n"
             "   → 所以『推高利用率』不是榨硬件，是摊薄固定冗余开销",
             size=14, color=COLOR_HIGHLIGHT)
    add_footer(s, 7, total)

    # Slide 8 — 四因素与 Cost_Model 的关系图
    s = pres.slides.add_slide(layout)
    add_header(s, "四因素如何对应到 Cost_Model 顶层公式",
               "一张公式把四个维度全部吃进去")
    # 大公式
    add_rect(s, Inches(0.6), Inches(1.3), Inches(12.1), Inches(1.6),
             COLOR_WHITE, line=COLOR_PRIMARY)
    add_text(s, Inches(0.7), Inches(1.7), Inches(12.0), Inches(0.9),
             "C_Mtoken = (P_gpu + P_it × R_kWh × PUE) × 10⁶ / (T_eff × 3600)",
             size=22, bold=True, color=COLOR_PRIMARY, align=PP_ALIGN.CENTER)
    # 四列映射
    add_render_table(s,
                     ["四因素", "公式变量", "Cost_Model 字段", "敏感性弹性"],
                     [
                         ["① 硬件", "P_gpu", "p_gpu (USD/h)", "+0.97"],
                         ["② 电力 (电价)", "R_kWh", "r_kwh (USD/kWh)", "+0.028"],
                         ["② 电力 (IT 功率)", "P_it", "p_it (kW)", "+0.97 (含在 P_hour)"],
                         ["③ 能耗 (PUE 含制冷)", "PUE", "pue (—)", "+0.028"],
                         ["③ 能耗 (吞吐效率)", "T_eff", "t_eff (tokens/s)", "-1.0 (最敏感!)"],
                         ["④ 冗余 (利用率)", "U_gpu", "u_gpu (%)", "进入 C_eff"],
                         ["④ 冗余 (SLO)", "S_SLO", "s_slo (%)", "进入 C_eff"],
                         ["④ 冗余 (质量)", "Q", "q (0-1)", "进入 C_eff, CPEI"],
                     ],
                     Inches(0.6), Inches(3.3),
                     [Inches(2.6), Inches(2.0), Inches(3.5), Inches(3.9)],
                     row_h=Inches(0.34), font_pt=12)
    add_footer(s, 8, total)

    # Slide 9 — 行业通用性对比
    s = pres.slides.add_slide(layout)
    add_header(s, "对标行业：各家 TCO 模型的口径一致性",
               "四因素在不同文献中名称略异但结构一致")
    add_render_table(s,
                     ["来源", "硬件", "电力", "能耗/PUE", "冗余/可靠"],
                     [
                         ["Introl GPU TCO 5yr (2025)", "Hardware CapEx", "Electricity", "Cooling overhead", "Staff + Downtime"],
                         ["Disintermediate 10MW Model", "Accelerator CapEx", "Power infra", "Cooling systems", "Networking + Software"],
                         ["Spheron 2026 Guide", "GPU price / lease", "Monthly electricity", "PUE (1.15–1.4+)", "Utilization buffer"],
                         ["DataBank CoLo vs Cloud (2026)", "Hardware amortization", "Energy cost", "PUE & cooling", "HA / DR multiplier"],
                         ["arXiv 2502.01070 (FP8 TCO)", "CapEx", "OpEx (power)", "Cooling within TCO", "Reliability / yield"],
                         ["SiliconAnalysts TCO Tool", "Hardware", "Power", "Cooling + datacenter", "Staff + software"],
                         ["本研究 Cost_Model", "P_gpu", "P_it × R_kWh", "PUE 乘数", "U_gpu × S_SLO × Q"],
                     ],
                     Inches(0.5), Inches(1.4),
                     [Inches(3.5), Inches(2.2), Inches(2.2), Inches(2.2), Inches(2.2)],
                     row_h=Inches(0.46), font_pt=11)
    add_text(s, Inches(0.5), Inches(5.4), Inches(12.3), Inches(0.6),
             "✅ 四列在 6 家主流来源中全部出现；术语不同但维度一致",
             size=18, bold=True, color=COLOR_SUCCESS)
    add_text(s, Inches(0.5), Inches(5.9), Inches(12.3), Inches(1.0),
             "结论：本研究的『硬件 / 电力 / 能耗 / 冗余』四因素是 TCO 行业标准口径的中文化、面向管理层化表达",
             size=14, color=COLOR_TEXT)
    add_footer(s, 9, total)

    # Slide 10 — 四因素联动的关键图
    s = pres.slides.add_slide(layout)
    add_header(s, "为什么『四因素』不能分开看",
               "三个典型耦合场景")
    rows = [
        ("场景 A", "量化方案 (FP8 / INT4)",
         "硬件: 同 → 电力: ↓ 15% → 能耗: ↓ 25% → 冗余: Q 降 0.5–2%",
         "净 CPEI ↑ 1.8×"),
        ("场景 B", "拉满利用率 (无 CB 下加大 batch)",
         "硬件: 同 → 电力: ↑ → 能耗: 单位不变 → 冗余: SLO 失败 → 重试",
         "净 $/Mtoken ↑ 8%"),
        ("场景 C", "选址迁移 (加州 → 德州)",
         "硬件: 同 → 电力: ↓ 60% → 能耗: 同 → 冗余: 网络延迟冗余 ↑",
         "净 $/Mtoken ↓ 12%"),
    ]
    top = Inches(1.4)
    colors_row = [COLOR_SUCCESS, COLOR_WARN, COLOR_ACCENT]
    for (tag, name, detail, result), color in zip(rows, colors_row):
        add_rect(s, Inches(0.5), top, Inches(12.3), Inches(1.55),
                 COLOR_BG, line=color)
        add_text(s, Inches(0.7), top + Inches(0.1), Inches(2.0), Inches(0.5),
                 tag, size=20, bold=True, color=color)
        add_text(s, Inches(2.7), top + Inches(0.1), Inches(9.5), Inches(0.5),
                 name, size=18, bold=True, color=COLOR_TEXT)
        add_text(s, Inches(0.7), top + Inches(0.65), Inches(11.5), Inches(0.5),
                 detail, size=14, color=COLOR_TEXT)
        add_text(s, Inches(0.7), top + Inches(1.1), Inches(11.5), Inches(0.4),
                 "→ " + result, size=15, bold=True, color=color)
        top += Inches(1.7)
    add_footer(s, 10, total)

    # Slide 11 — 团队使用建议
    s = pres.slides.add_slide(layout)
    add_header(s, "团队如何用这套四因素做决策", "落地清单")
    items = [
        ("① 立项：硬件 + 电力 + 冗余 三因素先估算 Cost_Model 区间，不报单值"),
        ("② 选型：比较方案必须披露四因素变化，而不是只讲『性能提升 X×』"),
        ("③ 选址：R_kWh 和 PUE 做季度刷新；跨地区部署单独建模"),
        ("④ 运维：利用率监控落到『冗余』因素；低于 30% 触发告警"),
        ("⑤ 汇报：用 CPEI 压缩四因素；但跨团队讨论必须拆开每一项"),
        ("⑥ 迭代：新优化上线前必须计算 Balance = ΔG/G₀ ÷ ΔE/E₀ > 1"),
    ]
    top = Inches(1.4)
    for item in items:
        add_rect(s, Inches(0.5), top, Inches(12.3), Inches(0.7),
                 COLOR_BG, line=COLOR_MUTED)
        add_text(s, Inches(0.8), top + Inches(0.18), Inches(11.7), Inches(0.5),
                 item, size=17, color=COLOR_TEXT)
        top += Inches(0.85)
    add_footer(s, 11, total)

    # Slide 12 — 引用清单
    s = pres.slides.add_slide(layout)
    add_header(s, "完整引用清单（13 条 + 9 条新增）", "可回溯来源")
    add_text(s, Inches(0.5), Inches(1.3), Inches(6.0), Inches(0.5),
             "原研究文档登记（13）", size=16, bold=True, color=COLOR_PRIMARY)
    left_refs = [
        "[Ref-1] NVIDIA H100 Datasheet",
        "[Ref-2] MLPerf Inference Results",
        "[Ref-3] vLLM Documentation",
        "[Ref-4] TensorRT-LLM README",
        "[Ref-5] SGLang README",
        "[Ref-6] Hugging Face TGI",
        "[Ref-7] PagedAttention (arXiv 2309.06180)",
        "[Ref-8] FlashAttention-2 (arXiv 2307.08691)",
        "[Ref-9] Speculative Decoding (arXiv 2211.17192)",
        "[Ref-10] AWS EC2 P5",
        "[Ref-11] GCP A3 H100",
        "[Ref-12] Azure ND H100 v5",
        "[Ref-13] Uptime Institute 2024 PUE",
    ]
    top = Inches(1.8)
    for r in left_refs:
        add_text(s, Inches(0.5), top, Inches(6.2), Inches(0.3),
                 r, size=11, color=COLOR_TEXT)
        top += Inches(0.28)
    add_text(s, Inches(6.8), Inches(1.3), Inches(6.2), Inches(0.5),
             "本次四因素拆解新增（9）", size=16, bold=True, color=COLOR_HIGHLIGHT)
    right_refs = [
        "[N-1] Introl GPU TCO 5yr Model (2025)\n       https://introl.com/blog/gpu-infrastructure-tco-5-year-cost-model",
        "[N-2] Spheron AI Inference Power 2026\n       https://www.spheron.network/blog/ai-inference-power-electricity-cost-2026/",
        "[N-3] DataBank CoLo vs Cloud 2026\n       https://www.databank.com/resources/blogs/full-tco-breakdown-...",
        "[N-4] Disintermediate GPU TCO Analysis\n       https://www.disintermediate.global/insights/gpu-tco-analysis",
        "[N-5] Infra-Economics.com GPU Cluster\n       https://infra-economics.com/",
        "[N-6] arXiv 2502.01070 TCO with FP8\n       https://arxiv.org/abs/2502.01070",
        "[N-7] arXiv 2603.20224 Energy-per-Token\n       https://arxiv.org/abs/2603.20224",
        "[N-8] arXiv 2501.08219 DVFS Tradeoffs\n       https://arxiv.org/abs/2501.08219",
        "[N-9] arXiv 2505.09598 How Hungry is AI\n       https://arxiv.org/abs/2505.09598",
    ]
    top = Inches(1.8)
    for r in right_refs:
        add_text(s, Inches(6.8), top, Inches(6.4), Inches(0.55),
                 r, size=10, color=COLOR_TEXT)
        top += Inches(0.52)
    add_footer(s, 12, total)

    return pres


if __name__ == "__main__":
    out = os.path.abspath(os.path.join(
        os.path.dirname(__file__), "..", "推理成本四因素拆解-汇报.pptx"))
    pres = build_presentation()
    pres.save(out)
    print("saved:", out)
