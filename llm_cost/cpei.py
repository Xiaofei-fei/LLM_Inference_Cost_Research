"""llm_cost.cpei — CPEI (Cost-Performance Efficiency Index) 指标

本模块实现 design.md §Component 3 §3.3–§3.4 的 Layer-3 最终推荐指标。
核心是 **CPEI**：一个归一化到 Baseline 的无量纲评分。

顶层公式（design §3.4）::

    CPEI = (G / G₀) ** w_g
         * (C₀ / C) ** w_c
         * (E₀ / E) ** w_e
         * (Q / Q₀) ** w_q

其中：

- G, G₀  — Goodput（tokens/s），新方案 / Baseline
- C, C₀  — 单位成本（USD/Mtoken），新方案 / Baseline
- E, E₀  — 单 token 能耗（J/token），新方案 / Baseline
- Q, Q₀  — Quality_Retention（0–1），新方案 / Baseline
- w_g, w_c, w_e, w_q — 四维权重（0–1，和 = 1）

默认权重（design §3.4）::

    w_g = 0.30, w_c = 0.35, w_e = 0.15, w_q = 0.20

本模块另给出两个 Layer-3 辅助指标的纯函数实现：

- :func:`cost_adjusted_inference_acceleration_ratio` — 成本调整加速比
- :func:`energy_aware_cost_per_mtoken` — 能耗感知的百万 token 成本

以及一个可选指标：

- :func:`sla_constrained_token_cost_reduction_ratio` — SLA 约束下的成本节省率

设计不变式：

- 本模块所有公共函数均为 **纯函数**（无 I/O、无随机、无全局可变状态），
  对同一输入两次调用输出完全一致。
- 输入越界必须 raise :class:`CPEIInputError` / :class:`CPEIWeightError`，
  不得静默裁剪或外推（与 Cost_Model 的 P12 判据一致）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, fields

__all__ = [
    "CPEIWeightError",
    "CPEIInputError",
    "CPEIInputs",
    "DEFAULT_WEIGHTS",
    "validate_weights",
    "validate_inputs",
    "compute",
    "baseline_score",
    "cost_adjusted_inference_acceleration_ratio",
    "energy_aware_cost_per_mtoken",
    "sla_constrained_token_cost_reduction_ratio",
]


# ---------------------------------------------------------------------------
# 异常
# ---------------------------------------------------------------------------
class CPEIWeightError(ValueError):
    """CPEI 四维权重非法。

    触发场景：

    * 任一权重 ∉ ``[0.0, 1.0]``。
    * ``|w_g + w_c + w_e + w_q - 1.0| > 0.001``（P15 容差）。
    * 权重字典键名不是 ``{"w_g", "w_c", "w_e", "w_q"}``。
    """


class CPEIInputError(ValueError):
    """CPEI 数值输入非法。

    触发场景：

    * ``G / G0 / C / C0 / E / E0`` 不严格 > 0。
    * ``Q / Q0`` 不在 ``(0, 1]``（含 1，不含 0）。
    * 辅助函数输入越界（详见各函数 docstring）。
    """


# ---------------------------------------------------------------------------
# 默认权重（design §3.4）
# ---------------------------------------------------------------------------
DEFAULT_WEIGHTS: dict[str, float] = {
    "w_g": 0.30,
    "w_c": 0.35,
    "w_e": 0.15,
    "w_q": 0.20,
}

_WEIGHT_KEYS: tuple[str, ...] = ("w_g", "w_c", "w_e", "w_q")
_WEIGHT_SUM_TOL: float = 0.001

# design §Component 2 DEFAULTS 下 E_token 锚点（J/token）
# 由 P_it_default * 1000 / T_eff_default = 0.7 * 1000 / 2000 = 0.35
_E_TOKEN_ANCHOR: float = 0.35


# ---------------------------------------------------------------------------
# 数据模型 (DM6)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class CPEIInputs:
    """CPEI 输入 (DM6)。

    字段声明顺序即 :func:`validate_inputs` 的校验顺序。所有字段均为 float。

    字段
    ----
    g, g0 : float
        Goodput（tokens/s），必须 > 0。
    c, c0 : float
        单位成本（USD/Mtoken），必须 > 0。
    e, e0 : float
        单 token 能耗（J/token），必须 > 0。
    q, q0 : float
        Quality_Retention，必须 ∈ (0, 1]（含 1，不含 0）。
    w_g, w_c, w_e, w_q : float
        四维权重，每个 ∈ [0, 1]，和 = 1（容差 0.001）。
    """

    g: float
    g0: float
    c: float
    c0: float
    e: float
    e0: float
    q: float
    q0: float
    w_g: float
    w_c: float
    w_e: float
    w_q: float


# ---------------------------------------------------------------------------
# 校验
# ---------------------------------------------------------------------------
def validate_weights(weights: dict[str, float] | CPEIInputs) -> None:
    """校验 CPEI 四维权重归一性（P15 判据）。

    参数
    ----
    weights : dict[str, float] | CPEIInputs
        - 若为 dict：键名必须严格是 ``{"w_g", "w_c", "w_e", "w_q"}``。
        - 若为 :class:`CPEIInputs`：从对应字段读取。

    约束
    ----
    * 每个权重 ∈ ``[0.0, 1.0]``，否则 raise :class:`CPEIWeightError`。
    * ``abs(sum - 1.0) <= 0.001``，否则 raise :class:`CPEIWeightError`。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机，无全局状态。

    抛出
    ----
    CPEIWeightError
        任一权重越界，或权重和偏离 1.0 超过容差，或 dict 键名非法。
    """
    if isinstance(weights, CPEIInputs):
        values = {key: getattr(weights, key) for key in _WEIGHT_KEYS}
    else:
        extra_keys = set(weights.keys()) - set(_WEIGHT_KEYS)
        missing_keys = set(_WEIGHT_KEYS) - set(weights.keys())
        if extra_keys or missing_keys:
            raise CPEIWeightError(
                f"权重字典键非法：缺失 {sorted(missing_keys)}，"
                f"多余 {sorted(extra_keys)}；合法键为 {list(_WEIGHT_KEYS)}"
            )
        values = {key: float(weights[key]) for key in _WEIGHT_KEYS}

    for name in _WEIGHT_KEYS:
        value = values[name]
        if not (0.0 <= value <= 1.0):
            raise CPEIWeightError(f"{name} 越界：{value}，应在 [0, 1]")

    total = sum(values.values())
    if abs(total - 1.0) > _WEIGHT_SUM_TOL:
        raise CPEIWeightError(f"权重和非 1：{total}，容差 {_WEIGHT_SUM_TOL}")


def validate_inputs(inputs: CPEIInputs) -> None:
    """按 DM6 校验 :class:`CPEIInputs`。

    约束
    ----
    * ``g, g0, c, c0, e, e0`` 必须严格 > 0，否则 raise :class:`CPEIInputError`。
    * ``q, q0`` 必须 ∈ (0, 1]（含 1，不含 0），否则 raise :class:`CPEIInputError`。
    * 权重四维由 :func:`validate_weights` 校验。

    错误消息格式::

        "{field_name} 非法：传入值 {value}，约束 {constraint}"

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机，无全局状态。

    抛出
    ----
    CPEIInputError
        任一数值字段越界。
    CPEIWeightError
        权重非法（见 :func:`validate_weights`）。
    """
    _positive_fields = ("g", "g0", "c", "c0", "e", "e0")
    for name in _positive_fields:
        value = getattr(inputs, name)
        if not (value > 0.0):
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 > 0"
            )

    for name in ("q", "q0"):
        value = getattr(inputs, name)
        if not (0.0 < value <= 1.0):
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 ∈ (0, 1]"
            )

    validate_weights(inputs)


# ---------------------------------------------------------------------------
# 核心计算（design §3.4 顶层公式）
# ---------------------------------------------------------------------------
def compute(inputs: CPEIInputs) -> float:
    """计算 CPEI 无量纲评分（design §3.4 顶层公式）。

    公式::

        CPEI = (G / G₀) ** w_g
             * (C₀ / C) ** w_c
             * (E₀ / E) ** w_e
             * (Q / Q₀) ** w_q

    语义：

    - ``G / G₀``：Goodput 提升比；越大越好 → 正指数。
    - ``C₀ / C``：成本下降比（倒数）；越小 C 越好，倒数越大 → 正指数。
    - ``E₀ / E``：能耗下降比（倒数）；越小 E 越好，倒数越大 → 正指数。
    - ``Q / Q₀``：质量保持比；越大越好 → 正指数。

    Baseline 不变式（P3 判据）：
    当 ``G=G₀, C=C₀, E=E₀, Q=Q₀`` 时 ``CPEI ≡ 1.0``（任意合法权重下均成立）。

    参数
    ----
    inputs : CPEIInputs
        必然先经 :func:`validate_inputs` 校验。

    返回
    ----
    float
        CPEI 评分，> 0；> 1 表示优于 Baseline，< 1 表示劣于 Baseline。

    抛出
    ----
    CPEIInputError
        数值字段越界。
    CPEIWeightError
        权重非法。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机，无全局状态。
    """
    validate_inputs(inputs)

    g_term = math.pow(inputs.g / inputs.g0, inputs.w_g)
    c_term = math.pow(inputs.c0 / inputs.c, inputs.w_c)
    e_term = math.pow(inputs.e0 / inputs.e, inputs.w_e)
    q_term = math.pow(inputs.q / inputs.q0, inputs.w_q)

    return g_term * c_term * e_term * q_term


def baseline_score(weights: dict[str, float] | None = None) -> float:
    """返回 Baseline 场景下的 CPEI 评分（期望恰为 1.0，用于 P3 校验）。

    构造 ``G = G₀ = 100, C = C₀ = 1.0, E = E₀ = 1.0, Q = Q₀ = 1.0`` 的
    :class:`CPEIInputs`，以 ``weights``（默认 :data:`DEFAULT_WEIGHTS`）计算
    CPEI。由顶层公式可知结果与权重无关，恒为 1.0。

    参数
    ----
    weights : dict[str, float] | None
        四维权重字典；``None`` 表示使用 :data:`DEFAULT_WEIGHTS`。
        必须满足 :func:`validate_weights` 约束。

    返回
    ----
    float
        Baseline CPEI 评分，期望 ∈ ``[0.99, 1.01]``（实际恰为 1.0）。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机。
    """
    w = DEFAULT_WEIGHTS if weights is None else weights
    # 即使调用方传入 dict，也会在 validate_inputs → validate_weights 中校验
    inputs = CPEIInputs(
        g=100.0, g0=100.0,
        c=1.0, c0=1.0,
        e=1.0, e0=1.0,
        q=1.0, q0=1.0,
        w_g=w["w_g"], w_c=w["w_c"], w_e=w["w_e"], w_q=w["w_q"],
    )
    return compute(inputs)


# ---------------------------------------------------------------------------
# Layer-3 辅助指标（纯函数）
# ---------------------------------------------------------------------------
def cost_adjusted_inference_acceleration_ratio(
    g: float, g0: float, c: float, c0: float
) -> float:
    """成本调整加速比（design §3.3 Table）。

    公式::

        ratio = (G / G₀) * (C₀ / C)

    语义：吞吐提升（``G / G₀``）与成本下降（``C₀ / C``）的联合得分。
    ``ratio > 1`` 表示方案在"加速 × 降本"联合维度优于 Baseline。

    参数
    ----
    g, g0 : float
        Goodput（tokens/s），必须 > 0。
    c, c0 : float
        单位成本（USD/Mtoken），必须 > 0。

    返回
    ----
    float
        无量纲评分，> 0。

    抛出
    ----
    CPEIInputError
        任一输入 ≤ 0。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机。
    """
    for name, value in (("g", g), ("g0", g0), ("c", c), ("c0", c0)):
        if not (value > 0.0):
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 > 0"
            )
    return (g / g0) * (c0 / c)


def energy_aware_cost_per_mtoken(
    c_mtoken: float, e_token: float, alpha: float = 0.5
) -> float:
    """能耗感知的百万 token 成本（design §3.3 Table）。

    公式::

        e_norm = e_token / E_TOKEN_ANCHOR        # E_TOKEN_ANCHOR = 0.35 J/token
        result = c_mtoken * (1 + alpha * e_norm)

    其中 ``E_TOKEN_ANCHOR = 0.35 J/token`` 取自 Cost_Model DEFAULTS
    （``P_it_default * 1000 / T_eff_default = 0.7 * 1000 / 2000``）。
    该锚点使 ``e_token`` 归一化后 ≈ 1.0 时指标退化为 ``c_mtoken * (1 + alpha)``，
    避免因单位量级差异导致能耗项与成本项不可比。

    参数
    ----
    c_mtoken : float
        Cost_Model 输出的 C_Mtoken（USD/Mtoken），必须 ≥ 0。
    e_token : float
        Cost_Model 输出的 E_token（J/token），必须 ≥ 0。
    alpha : float
        能耗惩罚权重，必须 ≥ 0；默认 0.5。

    返回
    ----
    float
        能耗加权后的 USD/Mtoken，≥ ``c_mtoken``（当 ``e_token, alpha ≥ 0`` 时）。

    抛出
    ----
    CPEIInputError
        任一输入 < 0。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机。
    """
    for name, value in (
        ("c_mtoken", c_mtoken),
        ("e_token", e_token),
        ("alpha", alpha),
    ):
        if value < 0.0:
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 >= 0"
            )
    e_token_normalized = e_token / _E_TOKEN_ANCHOR
    return c_mtoken * (1.0 + alpha * e_token_normalized)


def sla_constrained_token_cost_reduction_ratio(
    c: float,
    c0: float,
    s_slo: float,
    slo_threshold: float = 95.0,
) -> float:
    """SLA 约束下的 token 成本节省率（design §3.3 Table，可选指标）。

    公式::

        if s_slo < slo_threshold:
            return 0.0
        else:
            return max(0.0, 1 - C / C₀)

    语义：仅当 SLO 达成率满足门槛时，才承认"成本节省"的有效性；否则
    强制归零，防止以牺牲延迟换成本下降的"刷分"行为。

    参数
    ----
    c, c0 : float
        单位成本（USD/Mtoken），必须 > 0。
    s_slo : float
        SLO 达成率（%，0–100），必须 ∈ [0, 100]。
    slo_threshold : float
        SLO 达成率门槛（%），默认 95.0；必须 ∈ [0, 100]。

    返回
    ----
    float
        无量纲节省率，∈ ``[0.0, 1.0)``；``0.0`` 表示未达 SLO 门槛
        或无节省（甚至负节省）。

    抛出
    ----
    CPEIInputError
        c / c0 ≤ 0，或 s_slo / slo_threshold ∉ [0, 100]。

    复杂度: O(1)。副作用: 纯函数，无 I/O，无随机。
    """
    for name, value in (("c", c), ("c0", c0)):
        if not (value > 0.0):
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 > 0"
            )
    for name, value in (("s_slo", s_slo), ("slo_threshold", slo_threshold)):
        if not (0.0 <= value <= 100.0):
            raise CPEIInputError(
                f"{name} 非法：传入值 {value}，约束 ∈ [0, 100]"
            )

    if s_slo < slo_threshold:
        return 0.0
    return max(0.0, 1.0 - c / c0)


# ---------------------------------------------------------------------------
# 字段顺序断言（辅助：避免 dataclass 重排导致 validate_inputs 行为漂移）
# ---------------------------------------------------------------------------
_EXPECTED_CPEI_FIELD_ORDER: tuple[str, ...] = (
    "g", "g0", "c", "c0", "e", "e0", "q", "q0",
    "w_g", "w_c", "w_e", "w_q",
)
assert tuple(f.name for f in fields(CPEIInputs)) == _EXPECTED_CPEI_FIELD_ORDER, (
    "CPEIInputs 字段顺序与 DM6 规范不一致"
)
