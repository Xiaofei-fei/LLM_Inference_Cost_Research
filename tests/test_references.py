"""Tests for llm_cost.references (Task 2)."""

from __future__ import annotations

from datetime import date

import pytest

from llm_cost.references import (
    REFERENCES,
    REGISTRY,
    Reference,
    Registry,
    validate_no_duplicate_ref_id,
)


TODAY = date(2026, 5, 13)


def _valid_kwargs(**overrides):
    base = dict(
        ref_id="Ref-1",
        title="Test Title",
        authors_or_org="Test Org",
        published_date=date(2024, 1, 1),
        url="https://example.com/doc",
        accessed_date=TODAY,
        kind="official_doc",
    )
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# Reference.__post_init__ 硬校验
# ---------------------------------------------------------------------------


class TestReferencePostInitValidations:
    """test_reference_post_init_validations."""

    def test_valid_reference_constructs_ok(self) -> None:
        ref = Reference(**_valid_kwargs())
        assert ref.ref_id == "Ref-1"

    @pytest.mark.parametrize(
        "bad_id",
        ["Ref1", "ref-1", "Ref-", "Ref-01a", "REFERENCE-1", "", "1-Ref"],
    )
    def test_ref_id_wrong_format_raises(self, bad_id: str) -> None:
        with pytest.raises(ValueError, match="ref_id"):
            Reference(**_valid_kwargs(ref_id=bad_id))

    @pytest.mark.parametrize(
        "bad_url",
        ["http://example.com", "ftp://example.com", "example.com", "//example.com", ""],
    )
    def test_url_non_https_raises(self, bad_url: str) -> None:
        with pytest.raises(ValueError, match="url"):
            Reference(**_valid_kwargs(url=bad_url))

    def test_accessed_date_none_raises(self) -> None:
        with pytest.raises(ValueError, match="accessed_date"):
            Reference(**_valid_kwargs(accessed_date=None))

    @pytest.mark.parametrize(
        "bad_kind",
        ["blog", "preprint", "", "OFFICIAL_DOC", "news"],
    )
    def test_kind_not_in_enum_raises(self, bad_kind: str) -> None:
        with pytest.raises(ValueError, match="kind"):
            Reference(**_valid_kwargs(kind=bad_kind))

    def test_published_date_none_is_allowed(self) -> None:
        # published_date 允许 None（例如 rolling documentation 页面）
        ref = Reference(**_valid_kwargs(published_date=None))
        assert ref.published_date is None


# ---------------------------------------------------------------------------
# Registry add / get / all
# ---------------------------------------------------------------------------


class TestRegistryAddGetAll:
    """test_registry_add_get_all."""

    def _make(self, n: int) -> Reference:
        return Reference(**_valid_kwargs(ref_id=f"Ref-{n}"))

    def test_add_duplicate_ref_id_raises(self) -> None:
        reg = Registry()
        reg.add(self._make(1))
        with pytest.raises(ValueError, match="已存在"):
            reg.add(self._make(1))

    def test_get_unknown_ref_id_raises_keyerror(self) -> None:
        reg = Registry()
        with pytest.raises(KeyError, match="Ref-42"):
            reg.get("Ref-42")

    def test_all_sorted_by_numeric_ref_id(self) -> None:
        reg = Registry()
        # 乱序添加
        for n in [10, 2, 1, 7, 100, 9]:
            reg.add(self._make(n))

        ordered = [r.ref_id for r in reg.all()]
        assert ordered == ["Ref-1", "Ref-2", "Ref-7", "Ref-9", "Ref-10", "Ref-100"]

    def test_get_returns_same_instance_added(self) -> None:
        reg = Registry()
        r = self._make(5)
        reg.add(r)
        assert reg.get("Ref-5") is r


# ---------------------------------------------------------------------------
# to_markdown
# ---------------------------------------------------------------------------


class TestToMarkdownFormat:
    """test_to_markdown_format."""

    def test_starts_with_section_heading(self) -> None:
        md = REGISTRY.to_markdown()
        assert md.startswith("## 参考文献")

    def test_each_entry_has_ref_footnote_marker(self) -> None:
        md = REGISTRY.to_markdown()
        # 至少每条 Reference 都应出现为 `[^Ref-N]` 前缀
        for ref in REGISTRY.all():
            assert f"[^{ref.ref_id}]" in md
        # 每条条目行都应以 [^Ref- 开头
        body_lines = [
            line
            for line in md.splitlines()
            if line and not line.startswith("##") and line.strip()
        ]
        assert body_lines, "to_markdown 输出无条目行"
        for line in body_lines:
            assert line.startswith("[^Ref-"), f"条目行格式异常: {line!r}"

    def test_entry_line_contains_accessed_tag(self) -> None:
        md = REGISTRY.to_markdown()
        for ref in REGISTRY.all():
            assert f"(accessed: {ref.accessed_date.isoformat()})" in md

    def test_entry_line_contains_url(self) -> None:
        md = REGISTRY.to_markdown()
        for ref in REGISTRY.all():
            assert ref.url in md


# ---------------------------------------------------------------------------
# 预登记 REFERENCES 的整体约束
# ---------------------------------------------------------------------------


class TestPreloadedReferencesCountAndUniqueness:
    """test_preloaded_references_count_and_uniqueness."""

    def test_at_least_twelve_references(self) -> None:
        assert len(REFERENCES) >= 12, f"REFERENCES 至少需要 12 条，当前 {len(REFERENCES)}"

    def test_no_duplicate_ref_id_in_preloaded(self) -> None:
        ids = [r.ref_id for r in REFERENCES]
        assert len(ids) == len(set(ids)), f"发现重复 ref_id: {ids}"

    def test_all_preloaded_pass_reference_validation(self) -> None:
        # 逐条重建 Reference 以触发 __post_init__ 校验
        for ref in REFERENCES:
            rebuilt = Reference(
                ref_id=ref.ref_id,
                title=ref.title,
                authors_or_org=ref.authors_or_org,
                published_date=ref.published_date,
                url=ref.url,
                accessed_date=ref.accessed_date,
                kind=ref.kind,
            )
            assert rebuilt == ref

    def test_module_registry_matches_preloaded(self) -> None:
        assert len(REGISTRY) == len(REFERENCES)
        for ref in REFERENCES:
            assert REGISTRY.get(ref.ref_id) == ref

    def test_validate_no_duplicate_passes_on_default_registry(self) -> None:
        validate_no_duplicate_ref_id(REGISTRY)

    def test_all_urls_are_https(self) -> None:
        for ref in REFERENCES:
            assert ref.url.startswith("https://"), f"非 https URL: {ref.url}"

    def test_all_accessed_date_non_null(self) -> None:
        for ref in REFERENCES:
            assert ref.accessed_date is not None
