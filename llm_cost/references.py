"""Reference_Registry for the LLM Inference Cost Optimization Framework.

本模块实现 design.md "Component 1 §1.4 引用与 Assumed_Value 体系" 所规定的
Reference_Registry 结构与接口，供后续任务（§1/§2/§4/§5/§8/§10 以及
correctness properties P7 / P8）复用。

导入方式：

    from llm_cost.references import REGISTRY, REFERENCES, Reference, Registry

REGISTRY 为模块加载时自动登记好 REFERENCES 的单例；可直接调用
REGISTRY.to_markdown() 生成 "## 参考文献" 章节。
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

__all__ = [
    "Reference",
    "Registry",
    "REFERENCES",
    "REGISTRY",
    "ReferenceKind",
    "validate_no_duplicate_ref_id",
]


# ---------------------------------------------------------------------------
# 数据模型
# ---------------------------------------------------------------------------

ReferenceKind = Literal[
    "official_doc",
    "paper",
    "vendor_blog",
    "cloud_pricing",
    "industry_report",
]

_ALLOWED_KINDS: frozenset[str] = frozenset(
    {
        "official_doc",
        "paper",
        "vendor_blog",
        "cloud_pricing",
        "industry_report",
    }
)

_REF_ID_PATTERN = re.compile(r"^Ref-\d+$")


@dataclass(frozen=True)
class Reference:
    """单条参考文献条目（DM1）。

    硬校验在 ``__post_init__`` 中执行：
    - ``ref_id`` 必须匹配 ``^Ref-\\d+$``
    - ``url`` 必须以 ``https://`` 开头
    - ``accessed_date`` 必须非 None
    - ``kind`` 必须是允许的枚举值
    """

    ref_id: str
    title: str
    authors_or_org: str
    published_date: date | None
    url: str
    accessed_date: date
    kind: ReferenceKind

    def __post_init__(self) -> None:
        # ref_id 格式
        if not isinstance(self.ref_id, str) or not _REF_ID_PATTERN.match(self.ref_id):
            raise ValueError(
                f"Reference.ref_id 非法：字段 ref_id 值 {self.ref_id!r} "
                f"不匹配正则 '^Ref-\\d+$'"
            )

        # url 必须是 https
        if not isinstance(self.url, str) or not self.url.startswith("https://"):
            raise ValueError(
                f"Reference.url 非法：字段 url 值 {self.url!r} "
                f"必须以 'https://' 开头"
            )

        # accessed_date 不得为 None
        if self.accessed_date is None:
            raise ValueError(
                "Reference.accessed_date 非法：字段 accessed_date 值 None 不被允许"
            )

        # kind 必须是允许枚举
        if self.kind not in _ALLOWED_KINDS:
            raise ValueError(
                f"Reference.kind 非法：字段 kind 值 {self.kind!r} "
                f"不在允许集合 {sorted(_ALLOWED_KINDS)!r} 中"
            )


# ---------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------


def _ref_id_numeric(ref_id: str) -> int:
    """抽取 ``Ref-N`` 中的数字 N，用于排序。"""
    return int(ref_id.split("-", 1)[1])


@dataclass
class Registry:
    """参考文献登记表，内部使用 dict 以 ref_id 为键保存。"""

    _items: dict[str, Reference] = field(default_factory=dict)

    def add(self, ref: Reference) -> None:
        """登记一条 Reference；重复 ref_id 时抛 ValueError。"""
        if ref.ref_id in self._items:
            raise ValueError(
                f"Registry.add 失败：ref_id={ref.ref_id!r} 已存在"
            )
        self._items[ref.ref_id] = ref

    def get(self, ref_id: str) -> Reference:
        """按 ref_id 查询；不存在抛 KeyError。"""
        if ref_id not in self._items:
            raise KeyError(f"Registry.get 失败：ref_id={ref_id!r} 不存在")
        return self._items[ref_id]

    def all(self) -> list[Reference]:
        """按 ref_id 数字部分升序返回全部 Reference。"""
        return sorted(self._items.values(), key=lambda r: _ref_id_numeric(r.ref_id))

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, ref_id: object) -> bool:
        return isinstance(ref_id, str) and ref_id in self._items

    def to_markdown(self) -> str:
        """渲染 "## 参考文献" 章节。

        每条条目形如：
        ``[^Ref-N] 标题. 作者/机构. 发表日期. URL (accessed: YYYY-MM-DD)``

        ``发表日期`` 若为 None 则写成 ``n.d.``（no date）。
        """
        lines: list[str] = ["## 参考文献", ""]
        for ref in self.all():
            published = (
                ref.published_date.isoformat() if ref.published_date is not None else "n.d."
            )
            accessed = ref.accessed_date.isoformat()
            lines.append(
                f"[^{ref.ref_id}] {ref.title}. {ref.authors_or_org}. "
                f"{published}. {ref.url} (accessed: {accessed})"
            )
        return "\n".join(lines) + "\n"


def validate_no_duplicate_ref_id(registry: Registry) -> None:
    """校验 Registry 中不存在重复 ref_id。

    实际上 Registry.add 已经在插入层阻止重复；本函数作为 Task 15 (P7/P8)
    的独立入口，额外对 ``registry._items`` 的键集合做一次冗余校验，防止
    外部绕过 add 直接写入 ``_items``。
    """
    seen: set[str] = set()
    for ref in registry.all():
        if ref.ref_id in seen:
            raise ValueError(
                f"validate_no_duplicate_ref_id 失败：检测到重复 ref_id={ref.ref_id!r}"
            )
        seen.add(ref.ref_id)


# ---------------------------------------------------------------------------
# 预登记参考文献清单（≥ 12 条真实来源；accessed_date 为任务执行日）
# ---------------------------------------------------------------------------

_ACCESSED = date(2026, 5, 13)


REFERENCES: list[Reference] = [
    Reference(
        ref_id="Ref-1",
        title="NVIDIA H100 Tensor Core GPU Datasheet",
        authors_or_org="NVIDIA Corporation",
        published_date=date(2023, 3, 1),
        url="https://resources.nvidia.com/en-us-tensor-core/nvidia-tensor-core-gpu-datasheet",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-2",
        title="MLPerf Inference: Datacenter Benchmark Results",
        authors_or_org="MLCommons",
        published_date=None,
        url="https://mlcommons.org/benchmarks/inference-datacenter/",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-3",
        title="vLLM: Easy, Fast, and Cheap LLM Serving with PagedAttention (Official Documentation)",
        authors_or_org="vLLM Project",
        published_date=None,
        url="https://docs.vllm.ai/en/latest/",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-4",
        title="TensorRT-LLM (GitHub README)",
        authors_or_org="NVIDIA Corporation",
        published_date=None,
        url="https://github.com/NVIDIA/TensorRT-LLM",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-5",
        title="SGLang: Structured Generation Language for LLMs (GitHub README)",
        authors_or_org="SGLang Team (LMSYS)",
        published_date=None,
        url="https://github.com/sgl-project/sglang",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-6",
        title="Hugging Face Text Generation Inference (TGI, GitHub README)",
        authors_or_org="Hugging Face",
        published_date=None,
        url="https://github.com/huggingface/text-generation-inference",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-7",
        title="Efficient Memory Management for Large Language Model Serving with PagedAttention",
        authors_or_org="Kwon et al.",
        published_date=date(2023, 9, 12),
        url="https://arxiv.org/abs/2309.06180",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-8",
        title="FlashAttention-2: Faster Attention with Better Parallelism and Work Partitioning",
        authors_or_org="Tri Dao",
        published_date=date(2023, 7, 17),
        url="https://arxiv.org/abs/2307.08691",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-9",
        title="Fast Inference from Transformers via Speculative Decoding",
        authors_or_org="Leviathan, Kalman, Matias",
        published_date=date(2022, 11, 30),
        url="https://arxiv.org/abs/2211.17192",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-10",
        title="Amazon EC2 P5 Instances (Official Product Page)",
        authors_or_org="Amazon Web Services",
        published_date=None,
        url="https://aws.amazon.com/ec2/instance-types/p5/",
        accessed_date=_ACCESSED,
        kind="cloud_pricing",
    ),
    Reference(
        ref_id="Ref-11",
        title="Google Cloud A3 VMs with NVIDIA H100 GPUs (Compute Engine GPUs)",
        authors_or_org="Google Cloud",
        published_date=None,
        url="https://cloud.google.com/compute/docs/gpus",
        accessed_date=_ACCESSED,
        kind="cloud_pricing",
    ),
    Reference(
        ref_id="Ref-12",
        title="Azure ND H100 v5-series Virtual Machines",
        authors_or_org="Microsoft Azure",
        published_date=None,
        url="https://learn.microsoft.com/en-us/azure/virtual-machines/sizes/gpu-accelerated/nd-h100-v5-series",
        accessed_date=_ACCESSED,
        kind="cloud_pricing",
    ),
    Reference(
        ref_id="Ref-13",
        title="Uptime Institute Global Data Center Survey 2024",
        authors_or_org="Uptime Institute",
        published_date=date(2024, 6, 18),
        url="https://uptimeinstitute.com/resources/research-and-reports/uptime-institute-global-data-center-survey-results-2024",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    # --- Ref-14 ~ Ref-23: LLMflation & TCO methodology ---
    Reference(
        ref_id="Ref-14",
        title="LLMflation: LLM Inference Cost Trend",
        authors_or_org="Guido Appenzeller (a16z)",
        published_date=None,
        url="https://a16z.com/llmflation-llm-inference-cost/",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-15",
        title="Inference Unit Economics: The True Cost Per Million Tokens",
        authors_or_org="Introl",
        published_date=date(2025, 12, 1),
        url="https://introl.com/blog/inference-unit-economics-true-cost-per-million-tokens-guide",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-16",
        title="True AI Costs at Scale",
        authors_or_org="DeepInfra",
        published_date=None,
        url="https://deepinfra.com/blog/inference-economics-ai-costs-at-scale",
        accessed_date=_ACCESSED,
        kind="vendor_blog",
    ),
    Reference(
        ref_id="Ref-17",
        title="Price Performance and the Future of AI",
        authors_or_org="Multiple authors (arXiv 2511.23455)",
        published_date=date(2025, 11, 1),
        url="https://arxiv.org/abs/2511.23455",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-18",
        title="How Continuous Batching Enables 23x Throughput in LLM Inference While Reducing P50 Latency",
        authors_or_org="Anyscale",
        published_date=date(2023, 6, 22),
        url="https://www.anyscale.com/blog/continuous-batching-llm-inference",
        accessed_date=_ACCESSED,
        kind="vendor_blog",
    ),
    Reference(
        ref_id="Ref-19",
        title="nvidia-smi's Lack of Attention (SC'24)",
        authors_or_org="arXiv 2312.02741",
        published_date=date(2024, 2, 22),
        url="https://arxiv.org/abs/2312.02741",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-20",
        title="Definition of Total Cost of Ownership (TCO)",
        authors_or_org="Gartner IT Glossary",
        published_date=None,
        url="https://www.gartner.com/en/information-technology/glossary/total-cost-of-ownership-tco/",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-21",
        title="AI Cloud TCO Model",
        authors_or_org="SemiAnalysis",
        published_date=date(2024, 4, 26),
        url="https://www.semianalysis.com/p/ai-cloud-tco-model",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-22",
        title="GPU Infrastructure TCO 5-Year Cost Model",
        authors_or_org="Introl",
        published_date=date(2025, 10, 1),
        url="https://introl.com/blog/gpu-infrastructure-tco-5-year-cost-model",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    Reference(
        ref_id="Ref-23",
        title="GPU Cluster TCO Calculator",
        authors_or_org="SiliconAnalysts",
        published_date=None,
        url="https://siliconanalysts.com/tools/cluster-tco",
        accessed_date=_ACCESSED,
        kind="industry_report",
    ),
    # --- Ref-24 ~ Ref-29: Implicit costs support ---
    Reference(
        ref_id="Ref-24",
        title="Unifying KV Cache Compression for Large Language Models with LeanKV",
        authors_or_org="arXiv 2412.03131",
        published_date=date(2024, 12, 4),
        url="https://arxiv.org/abs/2412.03131",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-25",
        title="LLM Batching: Static vs Continuous and Why It Matters for Throughput",
        authors_or_org="Premai.io",
        published_date=date(2025, 3, 15),
        url="https://blog.premai.io/llm-batching-static-vs-continuous-and-why-it-matters-for-throughput/",
        accessed_date=_ACCESSED,
        kind="vendor_blog",
    ),
    Reference(
        ref_id="Ref-26",
        title="The Tail at Scale",
        authors_or_org="Jeffrey Dean & Luiz Andre Barroso (Google, CACM)",
        published_date=date(2013, 2, 1),
        url="https://research.google/pubs/the-tail-at-scale/",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-27",
        title="LLM Serving Optimization: Continuous Batching, PagedAttention, and Chunked Prefill on H100 (2026)",
        authors_or_org="Spheron Network",
        published_date=date(2026, 1, 1),
        url="https://www.spheron.network/blog/llm-serving-optimization-continuous-batching-paged-attention/",
        accessed_date=_ACCESSED,
        kind="vendor_blog",
    ),
    Reference(
        ref_id="Ref-28",
        title="The State of FP8 KV-Cache and Attention Quantization in vLLM",
        authors_or_org="vLLM Project",
        published_date=date(2026, 3, 1),
        url="https://vllm.ai/blog/fp8-kvcache",
        accessed_date=_ACCESSED,
        kind="vendor_blog",
    ),
    Reference(
        ref_id="Ref-29",
        title="Paged KV-Cache Compression with Variable Compression Rates per Attention Head",
        authors_or_org="arXiv 2410.00161",
        published_date=date(2024, 10, 1),
        url="https://arxiv.org/abs/2410.00161",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    # --- Ref-30 ~ Ref-35: GPU utilization & power ---
    Reference(
        ref_id="Ref-30",
        title="NVIDIA Developer Forum: H100 vs A100 Power Ratio Discussion",
        authors_or_org="NVIDIA Developer Forum",
        published_date=date(2024, 12, 30),
        url="https://forums.developer.nvidia.com/t/fp64-performance-power-limitation-h100-vs-a100/356152",
        accessed_date=_ACCESSED,
        kind="official_doc",
    ),
    Reference(
        ref_id="Ref-31",
        title="Power-Aware Performance Analysis for Vision and Language Models",
        authors_or_org="arXiv 2603.16164",
        published_date=date(2026, 3, 1),
        url="https://arxiv.org/abs/2603.16164",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-32",
        title="Empirical Measurements of AI Training Power Demand on a GPU-Accelerated Node",
        authors_or_org="Brookhaven National Laboratory + Berkeley Lab (arXiv 2412.08602)",
        published_date=date(2024, 12, 12),
        url="https://arxiv.org/abs/2412.08602",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-33",
        title="A Comparative Study of power-capping NVIDIA H100 and H200",
        authors_or_org="arXiv 2604.11391",
        published_date=date(2026, 4, 1),
        url="https://arxiv.org/abs/2604.11391",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-34",
        title="The Impact of GPU DVFS on the Energy and Performance of Deep Learning",
        authors_or_org="arXiv 1905.11012",
        published_date=date(2019, 5, 27),
        url="https://arxiv.org/abs/1905.11012",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
    Reference(
        ref_id="Ref-35",
        title="Characterizing LLM Inference Energy-Performance Tradeoffs across Workloads and GPU Scaling",
        authors_or_org="arXiv 2501.08219",
        published_date=date(2025, 1, 14),
        url="https://arxiv.org/abs/2501.08219",
        accessed_date=_ACCESSED,
        kind="paper",
    ),
]


# ---------------------------------------------------------------------------
# 模块级单例 Registry：加载时自动把 REFERENCES 全部 add 进去
# ---------------------------------------------------------------------------


def _build_default_registry() -> Registry:
    registry = Registry()
    for ref in REFERENCES:
        registry.add(ref)
    validate_no_duplicate_ref_id(registry)
    return registry


REGISTRY: Registry = _build_default_registry()
