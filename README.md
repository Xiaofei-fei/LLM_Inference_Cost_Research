# LLM 推理优化成本评价框架

本仓库交付"大模型推理优化成本评价框架"的两件产物：面向技术团队的 `研究文档.md`（Single Source of Truth）与面向管理层的 `LLM推理成本与CPEI评价-汇报.pptx`（从文档派生）。核心共享资产为 `llm_cost/` 下的 Cost_Model、CPEI、Reference_Registry、Chart_Suite 与 Deck 生成器。

## 目录结构

- `llm_cost/`：Python 包，承载 Cost_Model、CPEI、参考文献注册表、图表与 Deck 生成器
- `tests/`：pytest + hypothesis 测试套件（对应 Correctness Properties P1–P15）
- `研究文档.md`：中文研究文档（单一事实源）
- `charts/`：由 `llm_cost.charts` 生成的 10 张 PNG 图表
- `_archive/`：既有产物归档（`.v1.*` 历史版本与旧 PPTX）

## 任务追踪

实施任务编号与依赖关系见 [`.kiro/specs/llm-inference-cost-optimization-framework/tasks.md`](../.kiro/specs/llm-inference-cost-optimization-framework/tasks.md)。
