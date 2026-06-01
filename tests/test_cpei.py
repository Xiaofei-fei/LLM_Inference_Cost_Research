"""Tests for llm_cost.cpei (Task 6).

覆盖 Correctness Properties:
- P3  CPEI Baseline = 1 (test_P3_*)
- P15 CPEI 权重归一 (test_P15_*)

以及 CPEI 单调性、输入校验与 Layer-3 辅助指标的手算数值用例。
"""

from __future__ import annotations

import math
from typing import Any

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from llm_cost.cpei import (
    DEFAULT_WEIGHTS,
    CPEIInputError,
    CPEIInputs,
    CPEIWeightError,
    baseline_score,
    compute,
    cost_adjusted_inference_acceleration_ratio,
    energy_aware_cost_per_mtoken,
    sla_constrained_token_cost_reduction_ratio,
    validate_inputs,
    validate_weights,
)


# ---------------------------------------------------------------------------
# Hypothesis 策略
# ---------------------------------------------------------------------------
def _pos_float(lo: float, hi: float) -> st.SearchStrategy[float]:
    return st.floats(
        min_value=lo, max_value=hi, allow_nan=False, allow_infinity=False
    )


@st.composite
def valid_cpei_inputs_strategy(draw: Any) -> CPEIInputs:
    """在合理区间内采样 CPEIInputs，权重固定为 DEFAULT_WEIGHTS 以简化。"""
    return CPEIInputs(
        g=draw(_pos_float(10.0, 10000.0)),
        g0=draw(_pos_float(10.0, 10000.0)),
        c=draw(_pos_float(0.01, 100.0)),
        c0=draw(_pos_float(0.01, 100.0)),
        e=draw(_pos_float(0.01, 10.0)),
        e0=draw(_pos_float(0.01, 10.0)),
        q=draw(_pos_float(0.01, 1.0)),
        q0=draw(_pos_float(0.01, 1.0)),
        w_g=DEFAULT_WEIGHTS["w_g"],
        w_c=DEFAULT_WEIGHTS["w_c"],
        w_e=DEFAULT_WEIGHTS["w_e"],
        w_q=DEFAULT_WEIGHTS["w_q"],
    )


@st.composite
def valid_weights_strategy(draw: Any) -> dict[str, float]:
    """生成满足 validate_weights 的合法权重字典（和严格 = 1.0，容差 0.001 内）。

    策略：先采 3 个 ∈ [0, 1] 的值，再计算 w_q = 1 - sum_others；用 assume
    过滤 w_q ∉ [0, 1] 的情况，避免偶发浮点漂移。
    """
    w_g = draw(_pos_float(0.0, 1.0))
    w_c = draw(_pos_float(0.0, max(0.0, 1.0 - w_g)))
    w_e = draw(_pos_float(0.0, max(0.0, 1.0 - w_g - w_c)))
    w_q = 1.0 - w_g - w_c - w_e
    # 浮点漂移时 w_q 可能略超出 [0, 1]
    assume(0.0 <= w_q <= 1.0)
    return {"w_g": w_g, "w_c": w_c, "w_e": w_e, "w_q": w_q}


@st.composite
def invalid_sum_weights_strategy(draw: Any) -> dict[str, float]:
    """生成 |sum - 1.0| > 0.001 的权重字典；所有分量各自 ∈ [0, 1]。"""
    w_g = draw(_pos_float(0.0, 1.0))
    w_c = draw(_pos_float(0.0, 1.0))
    w_e = draw(_pos_float(0.0, 1.0))
    w_q = draw(_pos_float(0.0, 1.0))
    total = w_g + w_c + w_e + w_q
    assume(abs(total - 1.0) > 0.001)
    return {"w_g": w_g, "w_c": w_c, "w_e": w_e, "w_q": w_q}


def _make_inputs(
    g: float = 100.0,
    g0: float = 100.0,
    c: float = 1.0,
    c0: float = 1.0,
    e: float = 1.0,
    e0: float = 1.0,
    q: float = 1.0,
    q0: float = 1.0,
    weights: dict[str, float] | None = None,
) -> CPEIInputs:
    w = DEFAULT_WEIGHTS if weights is None else weights
    return CPEIInputs(
        g=g, g0=g0, c=c, c0=c0, e=e, e0=e0, q=q, q0=q0,
        w_g=w["w_g"], w_c=w["w_c"], w_e=w["w_e"], w_q=w["w_q"],
    )


# ---------------------------------------------------------------------------
# P3 Baseline = 1
# ---------------------------------------------------------------------------
class TestCPEIP3Baseline:
    """P3：CPEI 在 G=G₀, C=C₀, E=E₀, Q=Q₀ 时等于 1.0（任意合法权重下成立）。"""

    def test_P3_baseline_score_is_one(self) -> None:
        """Validates: Requirements 7.4 (Property 3 / P3) —— 默认权重。"""
        assert baseline_score() == pytest.approx(1.0, abs=1e-9)

    @given(weights=valid_weights_strategy())
    def test_P3_cpei_baseline_any_weights(self, weights: dict[str, float]) -> None:
        """Validates: Requirements 7.4, 7.6 (Property 3 / P3) —— 任意合法权重。

        由顶层公式可知 baseline 下 1^w_g * 1^w_c * 1^w_e * 1^w_q = 1，
        与具体权重无关；但数值实现仍需在 [0.99, 1.01] 容差内。
        """
        inputs = _make_inputs(weights=weights)
        score = compute(inputs)
        assert 0.99 <= score <= 1.01, f"CPEI {score} 越出 [0.99, 1.01]"


# ---------------------------------------------------------------------------
# P15 权重归一
# ---------------------------------------------------------------------------
class TestCPEIP15WeightsNormalized:
    """P15：权重每个 ∈ [0, 1] 且 |sum - 1| ≤ 0.001。"""

    def test_P15_default_weights_valid(self) -> None:
        """Validates: Requirements 7.6 (Property 15 / P15)."""
        # 不应抛
        validate_weights(DEFAULT_WEIGHTS)
        assert sum(DEFAULT_WEIGHTS.values()) == pytest.approx(1.0, abs=1e-9)

    @given(weights=invalid_sum_weights_strategy())
    def test_P15_weights_sum_outside_tolerance_raises(
        self, weights: dict[str, float]
    ) -> None:
        """Validates: Requirements 7.6 (Property 15 / P15) —— PBT 负例。"""
        with pytest.raises(CPEIWeightError, match="权重和非 1"):
            validate_weights(weights)

    @pytest.mark.parametrize("bad_value", [-0.1, 1.1, -1e-3 - 0.001])
    @pytest.mark.parametrize("field", ["w_g", "w_c", "w_e", "w_q"])
    def test_P15_weight_out_of_range_raises(
        self, field: str, bad_value: float
    ) -> None:
        """任一权重越 [0, 1] 边界必 raise。"""
        weights = dict(DEFAULT_WEIGHTS)
        weights[field] = bad_value
        with pytest.raises(CPEIWeightError, match=field):
            validate_weights(weights)

    def test_P15_weight_key_names_wrong(self) -> None:
        """dict 键名必须严格是 {w_g, w_c, w_e, w_q}。"""
        bad = {"alpha": 0.25, "beta": 0.25, "gamma": 0.25, "delta": 0.25}
        with pytest.raises(CPEIWeightError, match="权重字典键非法"):
            validate_weights(bad)

    def test_P15_weight_missing_key_raises(self) -> None:
        bad = {"w_g": 0.3, "w_c": 0.35, "w_e": 0.35}  # 缺 w_q
        with pytest.raises(CPEIWeightError, match="权重字典键非法"):
            validate_weights(bad)


# ---------------------------------------------------------------------------
# CPEI 单调性
# ---------------------------------------------------------------------------
class TestCPEIMonotonicity:
    """固定其他维度，G↑ / C↓ / E↓ / Q↑ 均应使 CPEI 不减。"""

    def test_cpei_monotonic_in_G(self) -> None:
        low = _make_inputs(g=100.0)
        high = _make_inputs(g=200.0)
        assert compute(high) >= compute(low)
        assert compute(high) > compute(low)  # 严格单调（G > 0 且 w_g > 0）

    def test_cpei_monotonic_in_cost_decrease(self) -> None:
        high_cost = _make_inputs(c=2.0)
        low_cost = _make_inputs(c=1.0)
        # 成本下降（c 变小）→ CPEI 应上升
        assert compute(low_cost) >= compute(high_cost)
        assert compute(low_cost) > compute(high_cost)

    def test_cpei_monotonic_in_energy_decrease(self) -> None:
        high_e = _make_inputs(e=2.0)
        low_e = _make_inputs(e=1.0)
        assert compute(low_e) >= compute(high_e)
        assert compute(low_e) > compute(high_e)

    def test_cpei_monotonic_in_quality_increase(self) -> None:
        low_q = _make_inputs(q=0.5)
        high_q = _make_inputs(q=0.9)
        assert compute(high_q) >= compute(low_q)
        assert compute(high_q) > compute(low_q)


# ---------------------------------------------------------------------------
# 数值输入校验
# ---------------------------------------------------------------------------
class TestCPEIInputValidation:
    """validate_inputs 对 g/g0/c/c0/e/e0/q/q0 的约束。"""

    @pytest.mark.parametrize("field", ["g", "g0", "c", "c0", "e", "e0"])
    @pytest.mark.parametrize("bad_value", [0.0, -1.0, -1e-9])
    def test_positive_fields_non_positive_raise(
        self, field: str, bad_value: float
    ) -> None:
        kwargs: dict[str, float] = dict(
            g=100.0, g0=100.0, c=1.0, c0=1.0, e=1.0, e0=1.0, q=1.0, q0=1.0,
        )
        kwargs[field] = bad_value
        inputs = _make_inputs(**kwargs)
        with pytest.raises(CPEIInputError, match=field):
            validate_inputs(inputs)

    @pytest.mark.parametrize("field", ["q", "q0"])
    @pytest.mark.parametrize("bad_value", [0.0, -0.1, 1.01, 2.0])
    def test_q_out_of_unit_range_raises(
        self, field: str, bad_value: float
    ) -> None:
        kwargs: dict[str, float] = dict(
            g=100.0, g0=100.0, c=1.0, c0=1.0, e=1.0, e0=1.0, q=1.0, q0=1.0,
        )
        kwargs[field] = bad_value
        inputs = _make_inputs(**kwargs)
        with pytest.raises(CPEIInputError, match=field):
            validate_inputs(inputs)

    def test_helper_cost_adjusted_ratio_validates_inputs(self) -> None:
        with pytest.raises(CPEIInputError, match="g0"):
            cost_adjusted_inference_acceleration_ratio(g=100.0, g0=0.0, c=1.0, c0=1.0)
        with pytest.raises(CPEIInputError, match="c"):
            cost_adjusted_inference_acceleration_ratio(g=100.0, g0=100.0, c=-0.1, c0=1.0)

    def test_helper_energy_aware_cost_validates_inputs(self) -> None:
        with pytest.raises(CPEIInputError, match="c_mtoken"):
            energy_aware_cost_per_mtoken(c_mtoken=-0.1, e_token=0.35)
        with pytest.raises(CPEIInputError, match="e_token"):
            energy_aware_cost_per_mtoken(c_mtoken=0.5, e_token=-0.01)
        with pytest.raises(CPEIInputError, match="alpha"):
            energy_aware_cost_per_mtoken(c_mtoken=0.5, e_token=0.35, alpha=-0.5)

    def test_helper_sla_constrained_validates_inputs(self) -> None:
        with pytest.raises(CPEIInputError, match="c0"):
            sla_constrained_token_cost_reduction_ratio(c=0.3, c0=0.0, s_slo=95.0)
        with pytest.raises(CPEIInputError, match="s_slo"):
            sla_constrained_token_cost_reduction_ratio(c=0.3, c0=0.5, s_slo=-1.0)
        with pytest.raises(CPEIInputError, match="slo_threshold"):
            sla_constrained_token_cost_reduction_ratio(
                c=0.3, c0=0.5, s_slo=95.0, slo_threshold=150.0
            )


# ---------------------------------------------------------------------------
# Layer-3 辅助指标手算用例
# ---------------------------------------------------------------------------
class TestCPEIHelperMetrics:
    """design §3.3 Table 中三个辅助指标的纯数值断言。"""

    def test_cost_adjusted_ratio_handcalc(self) -> None:
        """G=2000, G0=1000, C=0.3, C0=0.5 → (2) × (5/3) ≈ 3.3333..."""
        ratio = cost_adjusted_inference_acceleration_ratio(
            g=2000.0, g0=1000.0, c=0.3, c0=0.5
        )
        assert ratio == pytest.approx(2.0 * (5.0 / 3.0), rel=1e-9)
        assert ratio == pytest.approx(3.3333333, rel=1e-6)

    def test_energy_aware_handcalc(self) -> None:
        """c=0.5, e=0.35 (anchor), alpha=0.5 → 0.5 × (1 + 0.5 × 1.0) = 0.75。"""
        out = energy_aware_cost_per_mtoken(c_mtoken=0.5, e_token=0.35, alpha=0.5)
        assert out == pytest.approx(0.75, rel=1e-9)

    def test_energy_aware_zero_energy_collapses_to_cost(self) -> None:
        """e=0 → 惩罚项归零，应退化为 c_mtoken 本身。"""
        out = energy_aware_cost_per_mtoken(c_mtoken=0.5, e_token=0.0, alpha=0.5)
        assert out == pytest.approx(0.5, rel=1e-9)

    def test_sla_constrained_above_threshold(self) -> None:
        """c=0.3, c0=0.5, s_slo=95, threshold=95 → 1 - 0.6 = 0.4。"""
        out = sla_constrained_token_cost_reduction_ratio(
            c=0.3, c0=0.5, s_slo=95.0, slo_threshold=95.0
        )
        assert out == pytest.approx(0.4, rel=1e-9)

    def test_sla_constrained_below_threshold(self) -> None:
        """s_slo < threshold → 强制 0.0，无论 c/c0 如何。"""
        out = sla_constrained_token_cost_reduction_ratio(
            c=0.3, c0=0.5, s_slo=90.0, slo_threshold=95.0
        )
        assert out == 0.0

    def test_sla_constrained_negative_saving_clipped_to_zero(self) -> None:
        """c > c0 (方案反而涨价) → max(0, 1 - c/c0) = 0.0。"""
        out = sla_constrained_token_cost_reduction_ratio(
            c=0.6, c0=0.5, s_slo=99.0, slo_threshold=95.0
        )
        assert out == 0.0


# ---------------------------------------------------------------------------
# compute 幂等（辅助性质，为 CPEI 的可复现性兜底）
# ---------------------------------------------------------------------------
class TestCPEICompute:
    @given(valid_cpei_inputs_strategy())
    def test_compute_finite_and_positive(self, inputs: CPEIInputs) -> None:
        score = compute(inputs)
        assert math.isfinite(score)
        assert score > 0.0

    @given(valid_cpei_inputs_strategy())
    def test_compute_idempotent(self, inputs: CPEIInputs) -> None:
        s1 = compute(inputs)
        s2 = compute(inputs)
        assert s1 == pytest.approx(s2, rel=1e-12)
