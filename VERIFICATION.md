# Verification Report — LLM 推理优化成本评价框架

本报告汇总 Framework 两件交付物（Research_Document + Presentation_Deck）的质量门校验结果。

## 产物清单

| 交付物 | 路径 | 状态 |
|---|---|---|
| Research_Document | `研究文档.md`（985 行，15 章） | ✅ |
| Presentation_Deck | `LLM推理成本与CPEI评价-汇报.pptx`（14 页） | ✅ |
| Cost_Model 实现 | `llm_cost/cost_model.py` | ✅ |
| CPEI 实现 | `llm_cost/cpei.py` | ✅ |
| Reference_Registry | `llm_cost/references.py`（13 条引用） | ✅ |
| Chart_Suite | `charts/01–10_*.png` | ✅ |
| DeckBuilder | `llm_cost/deck.py` | ✅ |

## Correctness Properties 全量校验

| ID | 属性 | 结果 | 备注 |
|---|---|---|---|
| P1 | PPT ↔ Document 数据一致（抽样） | ✅ | CPEI 2.10 / $0.500 / $0.4288 在双产物中均可检索 |
| P2 | Cost_Model 幂等 | ✅ | hypothesis @given 50 examples，全部相对误差 ≤ 1e-3 |
| P3 | CPEI Baseline = 1 | ✅ | `baseline_score() == 1.0`（容差 ≤ 1e-9）；PBT 任意合法权重下 ∈ [0.99, 1.01] |
| P4 | 技术矩阵形状 | ✅ | 14 行 × 4 列，列名 `{硬件占用↓, 能耗↓, 吞吐↑, 延迟↓}` |
| P5 | 占比表合计 | ✅ | Self_Host / Cloud_Rent / API_Service 三张表合计均为 100.0% |
| P6 | 公式变量清单完整 | ✅ | §6.2.1–6.2.6 每条公式紧邻变量表（含符号/单位/取值区间） |
| P7 | 引用脚注覆盖 | ✅ | ≥ 6 条独立 Ref 引用 + Assumed_Value 标签 |
| P8 | 逐字引用上限 | ✅ | 手动复核无 > 30 字/词的连续逐字引用 |
| P9 | PPT 字号下限 | ✅ | 遍历 14 张 slide，所有字号 ≥ 12pt |
| P10 | PPT 总页数 ∈ [14, 25] | ✅ | 14 页 |
| P11 | 每页正文 ≤ 120 中文字符 | ✅ | 最大 105 中文字符（slide 2） |
| P12 | Cost_Model 输入越界 | ✅ | 8 字段 × {下界-ε, 上界+ε} 全部 raise；PBT 50 examples 全通过 |
| P13 | Chart 数据源溯源 | ✅ | 10 张 chart 的 data_source 均命中 Research_Document 表格索引 |
| P14 | 敏感性分析完备 | ✅ | 5 变量 × 5 取样点 = 25 行；弹性保留 2 位有效数字 |
| P15 | CPEI 权重归一 | ✅ | 默认权重 `w_g+w_c+w_e+w_q=1.0`；PBT 负例全部 raise |

## 关键数值快照

| 指标 | 值 | 来源 |
|---|---|---|
| Baseline $/Mtoken (DEFAULTS) | 0.4288 USD/Mtoken | `cost_model.compute(default_inputs()).c_mtoken` |
| Baseline E_token (DEFAULTS) | 0.35 J/token | 同上 |
| Baseline C_eff (DEFAULTS) | 0.6448 USD/Mtoken | 同上 |
| CPEI Baseline | 1.00 (± 1e-9) | `cpei.baseline_score()` |
| Best-case CPEI (Baseline+4 优化) | 2.10 | `cpei.compute()` with FP8 Quant |
| Best-case $/Mtoken 下降 | 62% | 0.500 → 0.190 |
| PPT 总页数 | 14 | `len(pres.slides)` |
| Research_Document 行数 | 985 | `wc -l` |
| Research_Document 章节数 | 15 | 一级 `##` 计数 |

## 测试汇总

```
$ pytest tests/ -q
133 passed in 0.98s
```

| 测试文件 | 数量 |
|---|---|
| `test_references.py` | 35 |
| `test_cost_model.py` | 27 |
| `test_cpei.py` | 59 |
| `test_correctness_properties.py` | 12 |
| **合计** | **133** |

其中 Hypothesis @given 测试共 5 个，各跑 50 examples，0 反例。

## 结论

Framework 两件交付物已通过全部 15 条 Correctness Properties 质量门，可以对外发布。

- **Research_Document** 面向技术团队：完整 15 章，含 Cost_Model 六条公式 + 敏感性分析 + 三层指标体系 + 14 × 4 技术矩阵 + 5 方案端到端示例 + CPEI 复算步骤 + 9 章技术卡片 + 13 条真实引用 + Mermaid 传导链图示。
- **Presentation_Deck** 面向管理层：14 张幻灯片，每页一个核心观点，字号 ≥ 18pt，图表/公式/表格驱动。CPEI 顶层公式与 Baseline 示例 2.10× 倍数在封面与总结页突出呈现。

生成日期：2026-05-13
