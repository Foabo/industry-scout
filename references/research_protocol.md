# Research Protocol

## Role Order

1. Researcher：定义行业边界、拆价值链、从下游需求锚点做逆向供应链映射。
2. Evidence Auditor：只审证据等级和来源，不补充主观判断。
3. Bottleneck Analyst：继续向材料、设备、认证、标准、数据和客户切换成本钻，判断是否是真控制点。
4. Valuation Analyst：判断 PE 是否适用，拆 EPS 与 PE，标估值温度和压缩风险。
5. Skeptic：寻找替代路径、红旗、证伪条件和遗漏竞争者。
6. Report Writer：只基于通过证据准入的 claims 写报告。
7. Reviewer：最终检查 D/E 是否误入结论、关键公司证据是否足够、置信度是否应降级。

没有多 agent 环境时，按以上角色顺序在单 agent 内执行，并在报告中说明研究仍需独立复核。

每一轮研究必须写入文件，见 `references/research_state_machine.md`。不要依赖对话上下文保存研究状态。

## Autonomous Agent Loop

默认不要停在第一轮。第一轮通常只是把问题结构化并暴露缺口。Agent 必须继续执行验证任务：

1. 读取 `next_actions.md`。
2. 优先处理 high priority tasks。
3. 用 S/A/B/C 来源补证据；D/E 只能作为线索。
4. 更新 input JSON，而不是只在对话里解释。
5. 追加 JSONL 状态变更事件，运行 `workflow next` 生成下一轮快照。
6. 重复直到 report-ready、只剩监控项，或遇到真实阻塞。

如果无法继续，必须写明阻塞原因、缺失来源和受影响的 claim。

## Research Completeness

每份正式报告至少记录：

- 已查来源：公司披露、官方统计、采购/招标、专利、贸易/海关、标准/认证、新闻/招聘/社媒线索。
- 未查来源：原因、对结论影响、下一步优先级。
- 每个关键公司：公司处于该环节的证据、该环节关键的证据、估值适用性、证伪条件。
- 每个关键公司：下游需求锚点、逆向供应链链路、控制点测试、发现状态、红旗或降级项。

## Confidence Gate

- exploratory：主要是 D/E 线索或证据缺口明显。
- preliminary：有 S/A/B/C 正文证据，但交叉验证不足。
- report-ready：关键 claims 有多来源交叉验证，估值和风险经过 review。
