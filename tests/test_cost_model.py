"""Tests for llm_cost.cost_model (Task 6).

覆盖 Correctness Properties:
- P2  Cost_Model 幂等 (test_P2_compute_idempotent)
- P12 Cost_Model 输入越界 raise (test_P12_* 全家)

以及公式 2.2.1–2.2.6 的手算数值用例与敏感性分析结构校验。
"""

from __future__ import annotations

import math
from dataclasses import fields
from typing import Any

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from llm_cost.cost_model import (
    BOUNDS,
    DEFAULTS,
    CostInputs,
    CostModelInputError,
    CostOutputs,
    compute,
    default_inputs,
    sensitivity_analysis,
    validate_inputs,
)


# ---------------------------------------------------------------------------
# Hypothesis 策略
# ---------------------------------------------------------------------------
_FIELD_NAMES: tuple[str, ...] = tuple(f.name for f in fields(CostInputs))


def _bounded_float(name: str, *, lo_offset: float = 0.0) -> st.SearchStrategy[float]:
    """为某字段在其 BOUNDS 内采样 finite float。

    ``lo_offset`` 允许抬高下界（例如 u_gpu 需要 > 0 以避免 u_effective=0）。
    """
    lo, hi = BOUNDS[name]
    return st.floats(
        min_value=lo + lo_offset,
        max_value=hi,
        allow_nan=False,
        allow_infinity=False,
    )


@st.composite
def valid_cost_inputs_strategy(draw: Any) -> CostInputs:
    """在 BOUNDS 内采样 8 个字段，确保 compute 不会因 u_effective=0 而 raise。"""
    return CostInputs(
        p_gpu=draw(_bounded_float("p_gpu")),
        p_it=draw(_bounded_float("p_it")),
        r_kwh=draw(_bounded_float("r_kwh")),
        pue=draw(_bounded_float("pue")),
        t_eff=draw(_bounded_float("t_eff")),
        s_slo=draw(_bounded_float("s_slo")),
        q=draw(_bounded_float("q")),
        # u_gpu ∈ [0, 100]；若取 0 会让 U_effective=0 从而 compute raise。
        # 幂等性测试需要 compute 成功返回，所以抬高下界一点。
        u_gpu=draw(_bounded_float("u_gpu", lo_offset=0.1)),
    )


@st.composite
def baseline_and_variant_strategy(draw: Any) -> tuple[CostInputs, CostInputs]:
    """采样 baseline + variant，两者都在 BOUNDS 内且 u_gpu > 0。"""
    base = draw(valid_cost_inputs_strategy())
    variant = draw(valid_cost_inputs_strategy())
    return base, variant


# 供 P12 参数化使用
_FIELD_BOUND_EPS: float = 1e-6


# ---------------------------------------------------------------------------
# P2 幂等
# ---------------------------------------------------------------------------
class TestCostModelP2Idempotency:
    """P2：compute 对同一输入两次调用输出相对误差 ≤ 1e-3。"""

    @given(valid_cost_inputs_strategy())
    def test_P2_compute_idempotent(self, inputs: CostInputs) -> None:
        """Validates: Requirements 6.1 (Property 2 / P2)."""
        out1 = compute(inputs)
        out2 = compute(inputs)

        for f in fields(CostOutputs):
            v1 = getattr(out1, f.name)
            v2 = getattr(out2, f.name)
            # Saving / Balance 在无 baseline 时为 None
            if v1 is None and v2 is None:
                continue
            assert v1 is not None and v2 is not None
            assert math.isclose(
                v1, v2, rel_tol=1e-3, abs_tol=1e-12
            ), f"字段 {f.name} 幂等性失败: {v1!r} vs {v2!r}"


# ---------------------------------------------------------------------------
# P12 越界 raise
# ---------------------------------------------------------------------------
class TestCostModelP12OutOfRange:
    """P12：validate_inputs 对任一字段越界必须 raise CostModelInputError。"""

    @pytest.mark.parametrize("field_name", _FIELD_NAMES)
    def test_P12_below_lower_bound_raises(self, field_name: str) -> None:
        """Validates: Requirements 6.2 (Property 12 / P12) —— 下界-ε。"""
        lo, _hi = BOUNDS[field_name]
        kwargs = dict(DEFAULTS)
        kwargs[field_name] = lo - _FIELD_BOUND_EPS
        inputs = CostInputs(**kwargs)
        with pytest.raises(CostModelInputError) as exc_info:
            validate_inputs(inputs)
        assert field_name in str(exc_info.value)
        assert "越界" in str(exc_info.value)

    @pytest.mark.parametrize("field_name", _FIELD_NAMES)
    def test_P12_above_upper_bound_raises(self, field_name: str) -> None:
        """Validates: Requirements 6.2 (Property 12 / P12) —— 上界+ε。"""
        _lo, hi = BOUNDS[field_name]
        kwargs = dict(DEFAULTS)
        kwargs[field_name] = hi + _FIELD_BOUND_EPS
        inputs = CostInputs(**kwargs)
        with pytest.raises(CostModelInputError) as exc_info:
            validate_inputs(inputs)
        assert field_name in str(exc_info.value)
        assert "越界" in str(exc_info.value)

    def test_P12_u_effective_non_positive(self) -> None:
        """u_gpu=0 合法（在 BOUNDS 内），但会使 U_effective=0 → compute raise。"""
        kwargs = dict(DEFAULTS)
        kwargs["u_gpu"] = 0.0
        inputs = CostInputs(**kwargs)
        # validate_inputs 应通过（0 在 [0, 100] 内）
        validate_inputs(inputs)
        # 但 compute 应在 U_effective ≤ 0 时抛
        with pytest.raises(CostModelInputError, match="u_effective 非正"):
            compute(inputs)

    @given(
        field_name=st.sampled_from(_FIELD_NAMES),
        delta=st.floats(
            min_value=1e-6, max_value=1e6, allow_nan=False, allow_infinity=False
        ),
        below=st.booleans(),
    )
    def test_P12_hypothesis_out_of_range(
        self, field_name: str, delta: float, below: bool
    ) -> None:
        """Validates: Requirements 6.2 (Property 12 / P12) —— PBT 全域越界。

        随机抽取任一字段 + 抬高/压低 delta，构造越界输入并断言 raise。
        """
        lo, hi = BOUNDS[field_name]
        value = (lo - delta) if below else (hi + delta)
        # 过滤 delta 恰好使 value 仍落在 [lo, hi] 的情况（数值溢出为 -inf/+inf 时也视作越界）
        if math.isfinite(value):
            assume(not (lo <= value <= hi))

        kwargs = dict(DEFAULTS)
        kwargs[field_name] = value
        inputs = CostInputs(**kwargs)
        with pytest.raises(CostModelInputError) as exc_info:
            validate_inputs(inputs)
        assert field_name in str(exc_info.value)


# ---------------------------------------------------------------------------
# 公式 2.2.1–2.2.6 手算数值用例
# ---------------------------------------------------------------------------
class TestCostModelFormulaExamples:
    """对 design §2.2 六条公式各给一个 DEFAULTS 手算用例。

    手算参考（与 Task 4 保持一致，不得修改 DEFAULTS 后再调整期望值）：

    - P_hour     = 3.0 + 0.7 × 0.10 × 1.25              = 3.0875
    - C_Mtoken   = 3.0875 × 1e6 / (2000 × 3600)         ≈ 0.428819444
    - E_token    = 0.7 × 1000 / 2000                    = 0.35
    - C_elec_t   = 0.7 × 0.10 × 1.25 / (2000 × 3600)    ≈ 1.2152778e-8
    - C_eff      = C_Mtoken / (0.70 × 0.95 × 1.00)      ≈ 0.644841...
    """

    def test_formula_2_2_1_p_hour(self) -> None:
        out = compute(default_inputs())
        assert out.p_hour == pytest.approx(3.0875, rel=1e-6)

    def test_formula_2_2_2_c_mtoken(self) -> None:
        out = compute(default_inputs())
        expected = 3.0875 * 1e6 / (2000.0 * 3600.0)
        assert out.c_mtoken == pytest.approx(expected, rel=1e-6)
        assert out.c_mtoken == pytest.approx(0.4288194444, rel=1e-6)

    def test_formula_2_2_3_e_token(self) -> None:
        out = compute(default_inputs())
        assert out.e_token == pytest.approx(0.35, rel=1e-6)

    def test_formula_2_2_4_c_elec_token(self) -> None:
        out = compute(default_inputs())
        expected = (0.7 * 0.10 * 1.25) / (2000.0 * 3600.0)
        assert out.c_elec_token == pytest.approx(expected, rel=1e-6)
        assert out.c_elec_token == pytest.approx(1.215277778e-8, rel=1e-6)

    def test_formula_2_2_5_c_eff(self) -> None:
        out = compute(default_inputs())
        u_eff = 0.70 * 0.95 * 1.00
        expected = (3.0875 * 1e6 / (2000.0 * 3600.0)) / u_eff
        assert out.c_eff == pytest.approx(expected, rel=1e-6)
        assert out.c_eff == pytest.approx(0.64484127, rel=1e-5)

    def test_formula_2_2_6_saving_balance(self) -> None:
        """Baseline = DEFAULTS；variant: t_eff +20%, p_it +10%（均在 BOUNDS 内）。

        - Baseline c_mtoken ≈ 0.4288194
        - Variant p_hour = 3.0 + 0.77 × 0.10 × 1.25 = 3.09625
        - Variant c_mtoken = 3.09625e6 / (2400 × 3600) ≈ 0.3583622
        - Saving = 1 - 0.3583622 / 0.4288194 ≈ 0.164304...
        - Balance = (ΔG/G0) / (ΔE/E0) = (400/2000) / (0.07/0.7) = 0.2 / 0.1 = 2.0
        """
        baseline = default_inputs()
        variant_kwargs = dict(DEFAULTS)
        variant_kwargs["t_eff"] = 2400.0  # +20%
        variant_kwargs["p_it"] = 0.77     # +10%（仍在 [0.3, 1.0] 内）
        variant = CostInputs(**variant_kwargs)

        out = compute(variant, baseline=baseline)

        expected_variant_c_mtoken = (3.0 + 0.77 * 0.10 * 1.25) * 1e6 / (2400.0 * 3600.0)
        baseline_c_mtoken = 3.0875 * 1e6 / (2000.0 * 3600.0)
        expected_saving = 1.0 - expected_variant_c_mtoken / baseline_c_mtoken

        assert out.saving == pytest.approx(expected_saving, rel=1e-6)
        assert out.saving == pytest.approx(0.164304, rel=1e-4)
        assert out.balance == pytest.approx(2.0, rel=1e-6)


# ---------------------------------------------------------------------------
# 敏感性分析结构校验 (DM7)
# ---------------------------------------------------------------------------
class TestSensitivityAnalysis:
    """sensitivity_analysis 输出形状 + clipped 标记行为。"""

    def test_sensitivity_default_shape(self) -> None:
        variables = ["t_eff", "p_gpu", "r_kwh", "pue", "q"]
        df = sensitivity_analysis(default_inputs(), variables)

        # 5 变量 × 5 取样点 = 25 行
        assert len(df) == 25
        assert list(df.columns) == [
            "variable",
            "multiplier",
            "value",
            "c_mtoken",
            "elasticity",
            "clipped",
        ]
        # 每个变量各 5 行
        for var in variables:
            assert (df["variable"] == var).sum() == 5

    def test_sensitivity_clipped_marker(self) -> None:
        """p_it × 1.5 = 1.05 > BOUNDS[p_it].hi=1.0 → clipped=True, c_mtoken=NaN。"""
        df = sensitivity_analysis(default_inputs(), ["p_it"])
        row = df[(df["variable"] == "p_it") & (df["multiplier"] == 1.5)]
        assert len(row) == 1
        assert bool(row["clipped"].iloc[0]) is True
        assert math.isnan(float(row["c_mtoken"].iloc[0]))
        assert math.isnan(float(row["elasticity"].iloc[0]))

        # 而 p_it × 1.0 行应 clipped=False 且 c_mtoken 合理
        row_1x = df[(df["variable"] == "p_it") & (df["multiplier"] == 1.0)]
        assert bool(row_1x["clipped"].iloc[0]) is False
        assert not math.isnan(float(row_1x["c_mtoken"].iloc[0]))
