"""scripts/render_section_6.py — 渲染 Research_Document §6（推理成本量化模型）。

本脚本按 spec tasks.md Task 7 规定，把 Cost_Model (`llm_cost.cost_model`)
的公式、变量表、敏感性分析结果渲染为 Markdown 片段，并原位替换
`研究文档.md` 中 "## 6. 推理成本量化模型（Cost_Model）" 到下一个
"## " 级标题之间的全部内容。

关键不变式：

- 所有数值均由 `compute(default_inputs())` / `sensitivity_analysis(...)`
  直接产生，与 Task 4 单元测试数值一致。
- 脚本是纯函数式的渲染器，可被重复执行；两次运行结果字节级一致（Task 7 验收条件）。
- 敏感性分析表恰好 5 个变量 × 5 个取样点 = 25 行，满足 Property P14。

运行方式::

    python scripts/render_section_6.py

依赖: 已安装本仓库 `llm_cost` 包（见 pyproject.toml）。
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

# 允许脚本在 `python scripts/render_section_6.py` 下直接定位仓库根目录
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from llm_cost.cost_model import (  # noqa: E402  — 需要先扩展 sys.path
    compute,
    default_inputs,
    sensitivity_analysis,
)


# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------
def _fmt_sig(x: float, sig: int = 4) -> str:
    """按 `f"{x:.{sig}g}"` 渲染浮点数，统一消除 -0 显示。"""
    if x == 0:
        x = 0.0  # 规避 -0 / +0 的 str 差异
    return f"{x:.{sig}g}"


def _fmt_percent(multiplier: float) -> str:
    """把敏感性乘数 (0.50, 0.75, 1.00, 1.25, 1.50) 渲染为 '50%' 等。"""
    pct = multiplier * 100.0
    return f"{int(round(pct))}%"


def _render_sensitivity_table() -> str:
    """调用 `sensitivity_analysis` 得到 25 行敏感性结果并渲染为 Markdown 表格。"""
    df = sensitivity_analysis(
        default_inputs(),
        ["t_eff", "p_gpu", "r_kwh", "pue", "q"],
    )
    assert len(df) == 25, f"敏感性表行数必须为 25，实际 {len(df)}"

    header = [
        "| 变量 | 乘数 | 扰动后值 | $/Mtoken | 弹性 | 备注 |",
        "|---|---|---|---|---|---|",
    ]
    rows: list[str] = []
    for _, r in df.iterrows():
        variable = str(r["variable"])
        multiplier = float(r["multiplier"])
        value = float(r["value"])
        clipped = bool(r["clipped"])
        multiplier_str = _fmt_percent(multiplier)
        value_str = _fmt_sig(value, 4)
        if clipped:
            c_mtoken_str = "—"
            elasticity_str = "—"
            note = "越界"
        else:
            c_mtoken = float(r["c_mtoken"])
            elasticity = float(r["elasticity"])
            if math.isnan(c_mtoken) or math.isnan(elasticity):
                c_mtoken_str = "—"
                elasticity_str = "—"
                note = "越界"
            else:
                c_mtoken_str = _fmt_sig(c_mtoken, 4)
                # 弹性系数按 Task 7 要求使用 2 位有效数字
                elasticity_str = f"{elasticity + 0.0:.2g}"
                note = "—"
        rows.append(
            f"| {variable} | {multiplier_str} | {value_str} | "
            f"{c_mtoken_str} | {elasticity_str} | {note} |"
        )
    return "\n".join(header + rows)


def _baseline_numeric_examples() -> dict[str, str]:
    """从 Cost_Model 得到 §6.2 数值示例所需的字符串形式。"""
    inp = default_inputs()
    out = compute(inp)

    # 公式 2.2.6 手动构造 Variant 方案： T_eff +20%, P_it +10%, 其他同 DEFAULTS
    from dataclasses import replace  # 仅用于 Variant 构造

    variant = replace(inp, t_eff=inp.t_eff * 1.20, p_it=inp.p_it * 1.10)
    variant_out = compute(variant, baseline=inp)

    return {
        "p_hour": _fmt_sig(out.p_hour, 5),
        "c_mtoken": _fmt_sig(out.c_mtoken, 4),
        "e_token": _fmt_sig(out.e_token, 4),
        "c_elec_token": _fmt_sig(out.c_elec_token, 4),
        "c_eff": _fmt_sig(out.c_eff, 4),
        "saving": _fmt_sig(variant_out.saving, 3),
        "balance": _fmt_sig(variant_out.balance, 2),
        "c_new": _fmt_sig(variant_out.c_mtoken, 4),
    }


# ---------------------------------------------------------------------------
# §6 Markdown 模板
# ---------------------------------------------------------------------------
_SECTION_TEMPLATE = """\
## 6. 推理成本量化模型（Cost_Model）

本章基于 `llm_cost/cost_model.py` 的实现，给出推理成本量化模型的顶层公式、六条子公式、变量清单、敏感性分析与输入越界处理。所有数值均由 Cost_Model 模块直接计算产生，可在 Python 解释器中用 `from llm_cost.cost_model import compute, default_inputs; compute(default_inputs())` 独立复现。

### 6.1 顶层公式

单位百万 token 成本（USD/Mtoken）：

$$
C_{{\\text{{Mtoken}}}} = \\frac{{(P_{{\\text{{gpu}}}} + P_{{\\text{{it}}}} \\cdot R_{{\\text{{kWh}}}} \\cdot \\text{{PUE}}) \\cdot 10^6}}{{T_{{\\text{{eff}}}} \\cdot 3600}}
$$

其中 P_hour = P_gpu + P_it · R_kWh · PUE 是小时综合成本（USD/h）。以上公式与 design §Component 2 §2.1 一致。

### 6.2 六条子公式 + 变量表

#### 公式 2.2.1 — 每小时 GPU 综合成本

$$
P_{{\\text{{hour}}}} = P_{{\\text{{depreciation}}}} + P_{{\\text{{rent}}}} + P_{{\\text{{it}}}} \\cdot R_{{\\text{{kWh}}}} \\cdot \\text{{PUE}}
$$

本框架把 `P_depreciation + P_rent` 合并记为 `P_gpu`（USD/h），即 "GPU 综合小时价"。因此工程实现中 `P_hour = P_gpu + P_it · R_kWh · PUE`。

**变量说明**：

| 变量 | 符号 | 单位 | 取值区间 | 默认值 |
|---|---|---|---|---|
| GPU 小时价（折旧 + 租赁） | P_gpu | USD/h | 0.5–10 | 3.0 |
| IT 功率 | P_it | kW | 0.3–1.0 | 0.7 |
| 电价 | R_kWh | USD/kWh | 0.03–0.30 | 0.10 |
| PUE | PUE | — | 1.05–1.80 | 1.25 |

**数值示例**（使用 DEFAULTS 输入）：`P_hour = 3.0 + 0.7 × 0.10 × 1.25 = {p_hour} USD/h`。

#### 公式 2.2.2 — 每百万 token 成本

$$
C_{{\\text{{Mtoken}}}} = \\frac{{P_{{\\text{{hour}}}} \\cdot 10^6}}{{T_{{\\text{{eff}}}} \\cdot 3600}}
$$

**变量说明**：

| 变量 | 符号 | 单位 | 取值区间 | 默认值 |
|---|---|---|---|---|
| 有效吞吐 | T_eff | tokens/s | 10–10000 | 2000 |

**数值示例**：`C_Mtoken = {p_hour} × 1e6 / (2000 × 3600) ≈ {c_mtoken} USD/Mtoken`。

#### 公式 2.2.3 — 每 token 能耗（J/token）

$$
E_{{\\text{{token}}}} = \\frac{{P_{{\\text{{it}}}} \\cdot 1000}}{{T_{{\\text{{eff}}}}}}
$$

**变量说明**：同 2.2.2 的 T_eff + 2.2.1 的 P_it；其中 P_it 以 kW 表示，×1000 后得 W，再除以 tokens/s 即 J/token。

**数值示例**：`E_token = 0.7 × 1000 / 2000 = {e_token} J/token`。

#### 公式 2.2.4 — 每 token 电力成本（USD/token）

$$
C_{{\\text{{elec,token}}}} = \\frac{{P_{{\\text{{it}}}} \\cdot R_{{\\text{{kWh}}}} \\cdot \\text{{PUE}}}}{{T_{{\\text{{eff}}}} \\cdot 3600}}
$$

**数值示例**：`C_elec_token = 0.7 × 0.10 × 1.25 / (2000 × 3600) ≈ {c_elec_token} USD/token`。

#### 公式 2.2.5 — GPU 利用率修正后的有效单位成本

$$
U_{{\\text{{effective}}}} = \\frac{{U_{{\\text{{gpu}}}}}}{{100}} \\cdot \\frac{{S_{{\\text{{SLO}}}}}}{{100}} \\cdot Q
\\quad,\\quad
C_{{\\text{{eff}}}} = \\frac{{C_{{\\text{{Mtoken}}}}}}{{U_{{\\text{{effective}}}}}}
$$

**变量说明**：

| 变量 | 符号 | 单位 | 取值区间 | 默认值 |
|---|---|---|---|---|
| GPU 利用率 | U_gpu | % | 0–100 | 70 |
| SLO 达成率 | S_SLO | % | 50–100 | 95 |
| Quality_Retention | Q | 0–1 | 0.70–1.00 | 1.00 |

**数值示例**：`U_effective = 0.70 × 0.95 × 1.00 = 0.665`；`C_eff ≈ {c_mtoken} / 0.665 ≈ {c_eff} USD/Mtoken`。

#### 公式 2.2.6 — 成本节省率与性能-能耗平衡判据

$$
\\text{{Saving}} = 1 - \\frac{{C_{{\\text{{new}}}}}}{{C_{{\\text{{base}}}}}}
\\quad,\\quad
\\text{{Balance}} = \\frac{{\\Delta G / G_0}}{{\\Delta E / E_0}}
$$

Balance > 1 表示性能收益优于能耗增量；Balance ≤ 1 表示优化在能耗口径下不成立，需重新评估。若分母 ΔE/E₀ = 0（同能耗下吞吐提升），工程实现中 `Balance = math.inf`。

**数值示例**：Variant = {{T_eff + 20%, P_it + 10%, 其他同 DEFAULTS}}：

- C_base ≈ {c_mtoken}；C_new ≈ {c_new} → **Saving ≈ {saving}**（降本 {saving_pct}）
- ΔG/G₀ = 0.2；ΔE/E₀ = 0.1 → **Balance = {balance}**（收益边界达标）

### 6.3 敏感性分析（5 变量 × 5 取值点）

Baseline 固定为 Cost_Model DEFAULTS：`{{P_gpu=3.0, P_it=0.7, R_kWh=0.10, PUE=1.25, T_eff=2000, S_SLO=95, Q=1.0, U_gpu=70}}`。对每个变量在 `{{50%, 75%, 100%, 125%, 150%}}` 处扰动，输出 $/Mtoken 与弹性系数（elasticity = (ΔC/C₀) / (Δx/x₀)，2 位有效数字）。越界行标记为 `clipped`。

{sensitivity_table}

### 6.4 输入越界处理

Cost_Model 的 `validate_inputs()` 对 8 个输入字段按 DM2 声明的取值区间做闭区间校验；首个越界字段立即抛 `CostModelInputError`，错误消息格式：`"{{字段名}} 越界：传入值 {{值}}，允许区间 [{{lo}}, {{hi}}]"`。同时，`compute()` 在 `U_effective ≤ 0` 时抛 `CostModelInputError("u_effective 非正，不可计算 C_eff")`，防止除零传播。

该行为由 `tests/test_cost_model.py::TestCostModelP12OutOfRange` 的 PBT + 参数化测试覆盖（Correctness Property P12），保证不可静默裁剪或外推。
"""


def render_section_6() -> str:
    """根据 Cost_Model 实时计算，渲染完整的 §6 Markdown 片段（不含末尾两换行）。"""
    examples = _baseline_numeric_examples()
    saving_pct = f"{float(examples['saving']) * 100:.1f}%"
    sensitivity_table = _render_sensitivity_table()
    body = _SECTION_TEMPLATE.format(
        sensitivity_table=sensitivity_table,
        saving_pct=saving_pct,
        **examples,
    )
    return body


# ---------------------------------------------------------------------------
# 写回 研究文档.md
# ---------------------------------------------------------------------------
_DOC_PATH = _REPO_ROOT / "研究文档.md"
_SECTION_HEADER = "## 6. 推理成本量化模型（Cost_Model）"


def _replace_section(doc: str, new_section: str) -> str:
    """把 doc 中从 `## 6. 推理成本量化模型（Cost_Model）` 到下一个 `## `
    标题之间的段落整段替换为 `new_section`。"""
    lines = doc.splitlines(keepends=True)
    start_idx: int | None = None
    end_idx: int | None = None
    for i, line in enumerate(lines):
        stripped = line.rstrip("\n")
        if start_idx is None:
            if stripped == _SECTION_HEADER:
                start_idx = i
                continue
        else:
            if stripped.startswith("## ") and stripped != _SECTION_HEADER:
                end_idx = i
                break

    if start_idx is None:
        raise RuntimeError(f"研究文档.md 中未找到 '{_SECTION_HEADER}' 占位章节头")
    if end_idx is None:
        end_idx = len(lines)  # §6 之后无其他 ## 级标题，整段写到文末

    before = "".join(lines[:start_idx])
    after = "".join(lines[end_idx:])

    # 规范化 new_section 末尾：保证恰好一个空行与 after 衔接
    new_section_norm = new_section.rstrip("\n") + "\n\n"
    # 对最后一段（§6 之后再无标题）时 after 可能为空，补全文件末换行
    if after == "":
        return before + new_section_norm
    return before + new_section_norm + after


def main() -> None:
    rendered = render_section_6()
    doc = _DOC_PATH.read_text(encoding="utf-8")
    new_doc = _replace_section(doc, rendered)
    _DOC_PATH.write_text(new_doc, encoding="utf-8")
    byte_len = len(new_doc.encode("utf-8"))
    print(f"[§6] 已写入 {byte_len} 字节")


if __name__ == "__main__":
    main()
