"""llm_cost.cost_model — 推理成本量化模型 (Cost_Model)

本模块实现 design.md §Components and Interfaces → Component 2 中的 Cost_Model。
它提供：

- 数据模型 ``CostInputs`` / ``CostOutputs``（DM2 / DM3）
- 取值区间 ``BOUNDS`` 与默认值 ``DEFAULTS``
- 输入越界异常 ``CostModelInputError``
- 核心函数 ``validate_inputs`` / ``compute`` / ``sensitivity_analysis``
- 供 Research_Document §6.2 / §2.3 引用的变量表渲染器 ``to_markdown_variable_table``

设计不变式：

- 本模块所有公共函数均为 **纯函数**（无 I/O、无随机、无全局可变状态），
  对同一输入两次调用输出完全一致（P2 幂等判据）。
- 输入越界必须 raise ``CostModelInputError``，不得静默裁剪或外推（P12）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields
from typing import Literal  # noqa: F401  (保留以对齐 design 中的接口声明)

import pandas as pd

__all__ = [
    "CostModelInputError",
    "CostInputs",
    "CostOutputs",
    "BOUNDS",
    "DEFAULTS",
    "default_inputs",
    "validate_inputs",
    "compute",
    "sensitivity_analysis",
    "to_markdown_variable_table",
]


# ---------------------------------------------------------------------------
# 异常
# ---------------------------------------------------------------------------
class CostModelInputError(ValueError):
    """Cost_Model 输入非法。

    触发场景：

    * 任一输入字段落在 :data:`BOUNDS` 闭区间之外。
    * 计算 ``U_effective`` 时 u_gpu / s_slo / q 组合使有效利用率非正。
    """


# ---------------------------------------------------------------------------
# 数据模型 (DM2 / DM3)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CostInputs:
    """Cost_Model 输入 (DM2)。

    字段声明顺序即 :func:`validate_inputs` 的校验顺序，首个越界即 raise。
    """

    p_gpu: float  # GPU 小时价（USD/h），含折旧 + 租赁综合口径
    p_it: float   # IT 功率（kW）
    r_kwh: float  # 电价（USD/kWh）
    pue: float    # PUE（无量纲）
    t_eff: float  # 有效吞吐（tokens/s）
    s_slo: float  # SLO 达成率（%，0–100）
    q: float      # Quality_Retention（0–1）
    u_gpu: float  # GPU 利用率（%，0–100）


@dataclass(frozen=True)
class CostOutputs:
    """Cost_Model 输出 (DM3)。

    无 baseline 输入时 ``saving`` / ``balance`` 均为 ``None``。
    """

    p_hour: float                # USD/h                        (公式 2.2.1)
    c_mtoken: float              # USD/Mtoken                   (公式 2.2.2)
    e_token: float               # J/token                      (公式 2.2.3)
    c_elec_token: float          # USD/token                    (公式 2.2.4)
    c_eff: float                 # USD/Mtoken                   (公式 2.2.5)
    saving: float | None         # 无量纲 (0–1)，baseline 相对  (公式 2.2.6)
    balance: float | None        # 无量纲                      (公式 2.2.6)


# ---------------------------------------------------------------------------
# 区间与默认值
# ---------------------------------------------------------------------------
BOUNDS: dict[str, tuple[float, float]] = {
    # (lo, hi) 闭区间
    "p_gpu": (0.5, 10.0),
    "p_it": (0.3, 1.0),
    "r_kwh": (0.03, 0.30),
    "pue": (1.05, 1.80),
    "t_eff": (10.0, 10000.0),
    "s_slo": (50.0, 100.0),
    "q": (0.70, 1.00),
    "u_gpu": (0.0, 100.0),
}

DEFAULTS: dict[str, float] = {
    "p_gpu": 3.0,
    "p_it": 0.7,
    "r_kwh": 0.10,
    "pue": 1.25,
    "t_eff": 2000.0,
    "s_slo": 95.0,
    "q": 1.00,
    "u_gpu": 70.0,
}


def default_inputs() -> CostInputs:
    """返回由 :data:`DEFAULTS` 构造的 :class:`CostInputs`。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机。
    """
    return CostInputs(**DEFAULTS)


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------
def validate_inputs(inputs: CostInputs) -> None:
    """按 DM2 取值区间校验 :class:`CostInputs`。

    校验顺序 = ``CostInputs`` 字段声明顺序；首个越界字段立即
    raise :class:`CostModelInputError`，错误消息格式::

        "{field_name} 越界：传入值 {value}，允许区间 [{lo}, {hi}]"

    复杂度: O(n)，n = 字段数 (8)。副作用: 纯函数，无 I/O，无随机。
    """
    for field in fields(inputs):
        name = field.name
        value = getattr(inputs, name)
        lo, hi = BOUNDS[name]
        if not (lo <= value <= hi):
            raise CostModelInputError(
                f"{name} 越界：传入值 {value}，允许区间 [{lo}, {hi}]"
            )


# ---------------------------------------------------------------------------
# 核心计算 (公式 2.2.1 – 2.2.6)
# ---------------------------------------------------------------------------
def compute(
    inputs: CostInputs,
    baseline: CostInputs | None = None,
) -> CostOutputs:
    """按 design §2.2 六条公式计算 Cost_Model 输出。

    公式清单 (LaTeX 见 design.md §Component 2 §2.2):

    * **2.2.1** ``P_hour = p_gpu + p_it * r_kwh * pue``
      其中 ``p_gpu`` 已为折旧 + 租赁综合小时价（USD/h）。
    * **2.2.2** ``C_Mtoken = P_hour * 1e6 / (t_eff * 3600)``
    * **2.2.3** ``E_token = p_it * 1000 / t_eff``
      (kW → W 后除以 tokens/s，单位 J/token)
    * **2.2.4** ``C_elec_token = p_it * r_kwh * pue / (t_eff * 3600)``
    * **2.2.5** ``U_effective = (u_gpu/100) * (s_slo/100) * q``
      ``C_eff = C_Mtoken / U_effective``；U_effective ≤ 0 时 raise。
    * **2.2.6** 若提供 baseline：

        - ``Saving = 1 - C_Mtoken / C_base.c_mtoken``
        - ``Balance = (ΔG/G0) / (ΔE/E0)``；
          ΔE/E0 = 0 时定义 ``Balance = math.inf`` (无能耗代价)。

      若未提供 baseline：``saving = balance = None``。

    参数
    ----
    inputs : CostInputs
        主输入，必然先经 :func:`validate_inputs`。
    baseline : CostInputs | None
        可选 baseline；非 None 时同样校验，并递归一层计算其
        ``C_Mtoken`` 用于 Saving 比值。baseline 不再传入其自身
        baseline，避免无限递归。

    返回
    ----
    CostOutputs
        DM3 结构，全字段均为 ``float`` 或 ``None``。

    抛出
    ----
    CostModelInputError
        任一输入越界，或 U_effective ≤ 0。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机，无全局状态。
    """
    validate_inputs(inputs)
    if baseline is not None:
        validate_inputs(baseline)

    # 2.2.1 每小时 GPU 综合成本
    p_hour = inputs.p_gpu + inputs.p_it * inputs.r_kwh * inputs.pue

    # 2.2.2 每百万 token 成本
    c_mtoken = p_hour * 1e6 / (inputs.t_eff * 3600.0)

    # 2.2.3 每 token 能耗 (J/token)
    e_token = inputs.p_it * 1000.0 / inputs.t_eff

    # 2.2.4 每 token 电力成本 (USD/token)
    c_elec_token = (inputs.p_it * inputs.r_kwh * inputs.pue) / (
        inputs.t_eff * 3600.0
    )

    # 2.2.5 GPU 利用率修正后的有效单位成本
    u_effective = (inputs.u_gpu / 100.0) * (inputs.s_slo / 100.0) * inputs.q
    if u_effective <= 0:
        raise CostModelInputError("u_effective 非正，不可计算 C_eff")
    c_eff = c_mtoken / u_effective

    # 2.2.6 成本节省率 & 性能-能耗平衡判据
    saving: float | None
    balance: float | None
    if baseline is None:
        saving = None
        balance = None
    else:
        base_out = compute(baseline, baseline=None)
        saving = 1.0 - c_mtoken / base_out.c_mtoken

        # Balance = (ΔG/G0) / (ΔE/E0)
        if baseline.p_it == inputs.p_it:
            # 同能耗下吞吐收益定义为无穷大（无能耗代价）
            balance = math.inf
        elif baseline.p_it == 0:
            # DM2 保证 p_it ≥ 0.3，此分支理论不可达；保守返回 inf
            balance = math.inf
        else:
            delta_g_ratio = (inputs.t_eff - baseline.t_eff) / baseline.t_eff
            delta_e_ratio = (inputs.p_it - baseline.p_it) / baseline.p_it
            if delta_e_ratio == 0:
                balance = math.inf
            else:
                balance = delta_g_ratio / delta_e_ratio

    return CostOutputs(
        p_hour=p_hour,
        c_mtoken=c_mtoken,
        e_token=e_token,
        c_elec_token=c_elec_token,
        c_eff=c_eff,
        saving=saving,
        balance=balance,
    )


# ---------------------------------------------------------------------------
# 敏感性分析 (DM7)
# ---------------------------------------------------------------------------
_DEFAULT_SAMPLE_POINTS: tuple[float, ...] = (0.50, 0.75, 1.00, 1.25, 1.50)


def sensitivity_analysis(
    baseline: CostInputs,
    variables: list[str],
    sample_points: list[float] | None = None,
) -> pd.DataFrame:
    """对 Cost_Model 的任意输入变量做弹性敏感性分析。

    对每个 ``variable`` × 每个 ``multiplier`` 执行::

        new_value = baseline_value * multiplier

    若 ``new_value`` 越界（DM2 区间），则该行以 ``NaN`` 占位并标记
    ``clipped=True``，不抛异常；否则在 ``baseline`` 上仅替换该变量，
    调用 :func:`compute` 得到新的 ``c_mtoken``，并计算弹性::

        elasticity = ((c_mtoken - c_base) / c_base) / (multiplier - 1.0)

    当 ``multiplier == 1.0`` 时弹性定义为 ``0.0``（扰动为零）。

    参数
    ----
    baseline : CostInputs
        敏感性分析的基准点（也会参与 :func:`validate_inputs`）。
    variables : list[str]
        被扰动变量名，必须是 :class:`CostInputs` 合法字段名。
    sample_points : list[float] | None
        相对 baseline 的乘数；默认 ``[0.50, 0.75, 1.00, 1.25, 1.50]``。

    返回
    ----
    pandas.DataFrame
        列: ``variable, multiplier, value, c_mtoken, elasticity, clipped``，
        行数 = ``len(variables) * len(sample_points)``。弹性值保留原始
        float（P14 校验方便）；文档渲染时由调用方用 ``f"{x:.2g}"`` 格式化。

    抛出
    ----
    CostModelInputError
        baseline 越界，或 ``variables`` 含非法字段名。

    复杂度: O(len(variables) * len(sample_points))。
    副作用: 纯函数，无 I/O，无随机，无全局状态。
    """
    # baseline 必须先合法
    validate_inputs(baseline)

    points: tuple[float, ...] = (
        _DEFAULT_SAMPLE_POINTS if sample_points is None else tuple(sample_points)
    )

    valid_fields = {f.name for f in fields(CostInputs)}
    for var in variables:
        if var not in valid_fields:
            raise CostModelInputError(
                f"variables 含非法字段 {var!r}，合法字段为 {sorted(valid_fields)}"
            )

    base_out = compute(baseline, baseline=None)
    c_base = base_out.c_mtoken

    rows: list[dict[str, object]] = []
    for var in variables:
        base_value = getattr(baseline, var)
        for multiplier in points:
            new_value = base_value * multiplier
            lo, hi = BOUNDS[var]
            if not (lo <= new_value <= hi):
                rows.append(
                    {
                        "variable": var,
                        "multiplier": multiplier,
                        "value": new_value,
                        "c_mtoken": math.nan,
                        "elasticity": math.nan,
                        "clipped": True,
                    }
                )
                continue

            new_inputs = _replace_field(baseline, var, new_value)
            new_out = compute(new_inputs, baseline=None)

            if multiplier == 1.0:
                elasticity = 0.0
            else:
                elasticity = (
                    (new_out.c_mtoken - c_base) / c_base
                ) / (multiplier - 1.0)

            rows.append(
                {
                    "variable": var,
                    "multiplier": multiplier,
                    "value": new_value,
                    "c_mtoken": new_out.c_mtoken,
                    "elasticity": elasticity,
                    "clipped": False,
                }
            )

    df = pd.DataFrame(
        rows,
        columns=[
            "variable",
            "multiplier",
            "value",
            "c_mtoken",
            "elasticity",
            "clipped",
        ],
    )
    return df


def _replace_field(inputs: CostInputs, field_name: str, new_value: float) -> CostInputs:
    """返回将 ``inputs.<field_name>`` 替换为 ``new_value`` 的新 :class:`CostInputs`。

    内部辅助函数，避免显式 ``dataclasses.replace`` 在 type-check 时的字段名模糊。
    复杂度 O(1)，纯函数。
    """
    values = {f.name: getattr(inputs, f.name) for f in fields(inputs)}
    values[field_name] = new_value
    return CostInputs(**values)


# ---------------------------------------------------------------------------
# Markdown 渲染（供 Research_Document §6.2 / Task 7 引用）
# ---------------------------------------------------------------------------
_VARIABLE_TABLE_ROWS: tuple[tuple[str, str, str], ...] = (
    # (中文变量名, 符号, 单位)
    ("GPU 小时价", "P_gpu", "USD/h"),
    ("IT 功率", "P_it", "kW"),
    ("电价", "R_kWh", "USD/kWh"),
    ("PUE", "PUE", "—"),
    ("有效吞吐", "T_eff", "tokens/s"),
    ("SLO 达成率", "S_SLO", "%"),
    ("Quality_Retention", "Q", "0–1"),
    ("GPU 利用率", "U_gpu", "%"),
)

# 中文名 → CostInputs 字段名（用于从 BOUNDS / DEFAULTS 取值）
_VARIABLE_FIELD_MAP: dict[str, str] = {
    "GPU 小时价": "p_gpu",
    "IT 功率": "p_it",
    "电价": "r_kwh",
    "PUE": "pue",
    "有效吞吐": "t_eff",
    "SLO 达成率": "s_slo",
    "Quality_Retention": "q",
    "GPU 利用率": "u_gpu",
}


def _format_bound(value: float) -> str:
    """用最短无歧义表达输出区间端点：整数显示为 ``n``，否则 ``repr`` 的精简形式。"""
    if value == int(value):
        return f"{int(value)}"
    return f"{value:g}"


def to_markdown_variable_table() -> str:
    """渲染 Cost_Model 输入变量清单为 Markdown 表格。

    对应 design.md §Component 2 §2.3 "Cost_Model 输入（CostInputs）" 表格，
    字段: 变量 / 符号 / 单位 / 取值区间 / 默认值。

    复杂度: O(n)，n = 字段数 (8)。副作用: 纯函数，无 I/O，无随机。
    """
    lines = [
        "| 变量 | 符号 | 单位 | 取值区间 | 默认值 |",
        "|---|---|---|---|---|",
    ]
    for cn_name, symbol, unit in _VARIABLE_TABLE_ROWS:
        field_name = _VARIABLE_FIELD_MAP[cn_name]
        lo, hi = BOUNDS[field_name]
        default = DEFAULTS[field_name]
        lines.append(
            f"| {cn_name} | {symbol} | {unit} | "
            f"{_format_bound(lo)}–{_format_bound(hi)} | "
            f"{_format_bound(default)} |"
        )
    return "\n".join(lines)
