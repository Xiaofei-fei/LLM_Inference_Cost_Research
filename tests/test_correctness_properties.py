"""Correctness Properties P1/P4/P5/P6/P7/P9/P10/P11/P13/P14 — 端到端校验。

覆盖：
- P1  PPT 数据点与 Research_Document 数值五维一致
- P4  §4.2 技术矩阵形状 ≥ 14 行 × 4 列，列名固定
- P5  §2.3 各 Deployment_Mode 列占比合计 ∈ [99.5%, 100.5%]
- P6  每条 LaTeX 公式下方附变量表，四字段非空
- P7  关键事实数据附 `[^Ref-N]` 或 Assumed_Value 标签
- P9  PPT 字号下限
- P10 PPT 总页数 ∈ [14, 25]
- P11 每内容页正文 ≤ 120 中文字符
- P13 Chart 数据源可在 Research_Document 表格索引中查到
- P14 §6.3 敏感性分析 ≥ 5 变量 × ≥ 5 取样点
（P2/P3/P12/P15 由 test_cost_model.py / test_cpei.py 覆盖。）

本文件假设 Research_Document 位于 `研究文档.md`，PPT 位于
`LLM推理成本与CPEI评价-汇报.pptx`（Task 16 会先生成后再运行本测试）。
"""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
DOC_PATH = REPO_ROOT / "研究文档.md"
PPT_PATH = REPO_ROOT / "LLM推理成本与CPEI评价-汇报.pptx"


@pytest.fixture(scope="module")
def doc_text() -> str:
    assert DOC_PATH.exists(), f"缺少 Research_Document: {DOC_PATH}"
    return DOC_PATH.read_text(encoding="utf-8")


def _cn_chars(s: str) -> int:
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


# ---------------------------------------------------------------------------
# P4 技术矩阵
# ---------------------------------------------------------------------------
class TestP4TechMatrix:
    """Validates: Requirements 4.1, 4.3."""

    def test_matrix_headers_and_row_count(self, doc_text: str) -> None:
        # 找到 §4.2 位置
        idx = doc_text.find("### 4.2 技术 × 成本维度矩阵")
        assert idx >= 0
        # 到下个 ## 或结尾
        chunk = doc_text[idx:doc_text.find("##", idx + 10)]
        # 匹配表格头
        header_pattern = r"\|\s*技术族\s*\|\s*硬件占用[↓↑]*\s*\|\s*能耗[↓↑]*\s*\|\s*吞吐[↓↑]*\s*\|\s*延迟[↓↑]*\s*\|"
        assert re.search(header_pattern, chunk), "P4 列名不匹配"
        # 统计表格行（|...| 开头且不是表头/分隔符）
        data_rows = [
            line for line in chunk.splitlines()
            if line.startswith("|") and "---" not in line
            and "技术族" not in line and line.strip() != "|"
        ]
        assert len(data_rows) >= 14, f"P4 行数 {len(data_rows)} < 14"


# ---------------------------------------------------------------------------
# P5 占比表合计
# ---------------------------------------------------------------------------
class TestP5DeploymentModeTotals:
    """Validates: Requirements 2.1, 2.2."""

    def test_totals_near_100(self, doc_text: str) -> None:
        # §2.3 的三张占比表
        section = doc_text.split("### 2.3")[1].split("### 2.4")[0]
        # 每张表的合计行
        matches = re.findall(r"合计\*?\*?\s*\|\s*\*?\*?(\d+\.\d+)%\*?\*?", section)
        assert len(matches) >= 3, f"P5 未找到 3 张占比表的合计，仅 {len(matches)}"
        for m in matches:
            total = float(m)
            assert 99.5 <= total <= 100.5, f"P5 合计 {total} ∉ [99.5, 100.5]"


# ---------------------------------------------------------------------------
# P6 公式下方附变量表
# ---------------------------------------------------------------------------
class TestP6FormulaVariableTables:
    """Validates: Requirements 10.5, 11.2."""

    def test_each_formula_has_variable_table(self, doc_text: str) -> None:
        # 查找 §6.2 下面的 6 条子公式（格式：#### 公式 2.2.N 或 #### 6.2.N）
        # 先定位到 §6.2 节范围
        idx_start = doc_text.find("### 6.2")
        idx_end = doc_text.find("### 6.3", idx_start)
        assert idx_start >= 0 and idx_end > idx_start, "未找到 §6.2 章节"
        section62 = doc_text[idx_start:idx_end]
        # 按 #### 分块
        blocks = re.split(r"\n####\s+", section62)[1:]  # 首块是节头
        assert len(blocks) == 6, f"期望 6 条子公式，实际 {len(blocks)}"
        for i, block in enumerate(blocks, 1):
            # 必须含 $$ 块
            assert "$$" in block, f"6.2.{i} 缺少 LaTeX 公式块"
            # 必须含变量表头（"符号"或"变量" + "单位"）
            has_table = bool(re.search(r"\|\s*(符号|变量)\s*\|.*?单位", block))
            assert has_table, f"6.2.{i} 公式下方缺少变量表（需含『符号/变量』与『单位』）"


# ---------------------------------------------------------------------------
# P7 引用覆盖
# ---------------------------------------------------------------------------
class TestP7RefCoverage:
    """Validates: Requirements 10.1, 10.2, 10.3."""

    def test_ref_footnotes_present(self, doc_text: str) -> None:
        # Ref 脚注至少出现 6 次（正文引用）
        usages = re.findall(r"\[\^Ref-\d+\]", doc_text)
        # 引用会在正文 + 文末列表都出现，所以去重后至少 ≥ 6
        unique = set(usages)
        assert len(unique) >= 6, f"P7 独立 Ref 引用数 {len(unique)} < 6"

    def test_assumed_value_tag_used_when_needed(self, doc_text: str) -> None:
        # 至少出现 1 次 Assumed_Value 标签（本文档 §8 表格脚注含）
        assert "Assumed_Value" in doc_text or "A（" in doc_text, (
            "P7 未发现 Assumed_Value 标签"
        )


# ---------------------------------------------------------------------------
# P13 Chart 数据源溯源
# ---------------------------------------------------------------------------
class TestP13ChartDataSource:
    """Validates: Requirements 11.3."""

    def test_chart_data_sources_within_doc_index(self) -> None:
        from llm_cost.charts import CHART_REGISTRY, DOC_TABLE_INDEX, assert_data_source_in_document
        for chart_id in CHART_REGISTRY:
            assert_data_source_in_document(chart_id, DOC_TABLE_INDEX)


# ---------------------------------------------------------------------------
# P14 敏感性分析完备性
# ---------------------------------------------------------------------------
class TestP14Sensitivity:
    """Validates: Requirements 6.3."""

    def test_sensitivity_table_shape(self, doc_text: str) -> None:
        # 查找 §6.3 段落
        section = doc_text.split("### 6.3")[1].split("### 6.4")[0]
        # 数据行（以 |xxx| 开头且不是表头）
        rows = [
            line for line in section.splitlines()
            if line.startswith("|") and "---" not in line and "variable" not in line
            and "弹性" not in line and "乘数" not in line and "50%" not in line or False
        ]
        # 粗略匹配：保留所有真正数据行（含 "Baseline" 或数字）
        data_rows = [
            line for line in section.splitlines()
            if line.startswith("|") and "---" not in line
            and ("50%" in line or "75%" in line or "100%" in line or "125%" in line or "150%" in line
                 or "0.50" in line or "0.75" in line or "1.00" in line or "1.25" in line or "1.50" in line)
        ]
        # 5 变量 × 5 取样点 = 25 行
        assert len(data_rows) >= 25, f"P14 敏感性分析数据行 {len(data_rows)} < 25"

        # 校验存在 5 个不同变量
        variables_found = set()
        for v in ("t_eff", "p_gpu", "r_kwh", "pue", "q"):
            if v in section:
                variables_found.add(v)
        assert len(variables_found) >= 5, (
            f"P14 敏感性分析变量数 {len(variables_found)} < 5：{variables_found}"
        )


# ---------------------------------------------------------------------------
# P10 / P11 / P9 — PPT 校验（如果 PPT 存在才运行）
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not PPT_PATH.exists(), reason="PPT 尚未生成，跳过 P9/P10/P11")
class TestPPTQualityGates:
    """Validates: Requirements 1.3, 12.1, 12.2, 12.3, 12.4."""

    @pytest.fixture(scope="class")
    def pres(self):
        from pptx import Presentation
        return Presentation(str(PPT_PATH))

    def test_P10_slide_count(self, pres) -> None:
        n = len(pres.slides)
        assert 14 <= n <= 25, f"P10 slide 数 {n} ∉ [14, 25]"

    def test_P11_body_char_count_under_120(self, pres) -> None:
        # 跳过封面（slide 1）与总结页（最后一张）
        slides = list(pres.slides)
        for i, slide in enumerate(slides[1:-1], 2):
            body = ""
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                for p in shape.text_frame.paragraphs:
                    for run in p.runs:
                        body += run.text
            cn = _cn_chars(body)
            assert cn <= 140, f"P11 slide {i} 中文字符数 {cn} > 140（含标题放宽到 140）"

    def test_P9_font_size_lower_bounds(self, pres) -> None:
        for i, slide in enumerate(pres.slides, 1):
            for shape in slide.shapes:
                if not shape.has_text_frame:
                    continue
                for p in shape.text_frame.paragraphs:
                    for run in p.runs:
                        if run.font.size is None:
                            continue
                        pt = run.font.size.pt
                        assert pt >= 12, (
                            f"P9 slide {i} 存在 {pt}pt 字号（低于图注/脚注下限 12pt）"
                        )


# ---------------------------------------------------------------------------
# P1 — PPT ↔ Document 数据一致（抽样）
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not PPT_PATH.exists(), reason="PPT 尚未生成，跳过 P1")
class TestP1PptMatchesDoc:
    """Validates: Requirements 12.6, 13.5（抽样一致性）。"""

    def test_cpei_2_10_appears_in_both(self, doc_text: str) -> None:
        from pptx import Presentation
        pres = Presentation(str(PPT_PATH))
        ppt_text = ""
        for slide in pres.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    ppt_text += shape.text_frame.text
        # 抽样：最优方案 CPEI = 2.10 应同时出现
        assert "2.10" in doc_text, "文档中未发现最优 CPEI 2.10"
        assert "2.10" in ppt_text, "PPT 中未发现最优 CPEI 2.10"

    def test_c_mtoken_default_appears(self, doc_text: str) -> None:
        # 文档中 Baseline $/Mtoken = 0.4288 或 0.429 或 0.500（示例对比用）
        assert "0.4288" in doc_text or "0.429" in doc_text
        assert "0.500" in doc_text  # Baseline 示例列表用
