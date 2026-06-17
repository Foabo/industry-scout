---
name: industry-scout
description: 当用户想快速了解一个行业、拆解价值链、寻找关键公司、识别利润池或供给瓶颈、评估证据等级、生成行业研究报告时触发。适用于行业初筛、公司地图、产业链控制点分析、投资研究前置调研，但不输出买入或卖出建议。
---

# Industry Scout

用于把一个行业问题整理成可验证的研究框架：边界、价值链、利润池、卡点公司、证据等级、风险和后续验证任务。

维护或扩展本项目时，先读 `docs/positioning.md` 和 `docs/architecture.md`，确认新增能力应该进入 Skill、CLI Tool、`references/`，还是由 AI 判断完成。

## 默认研究范围

如果用户没有说明，先采用：

- 地域：global
- 时间尺度：未来 6-18 个月
- 目的：行业理解和候选公司发现
- 输出：Markdown 行业研究报告

如果行业、地域、目的或时间尺度会明显影响结论，先做 Scope Gate，向用户确认。

## 主工作流

使用 `workflow` 命令组作为唯一多轮研究入口：

```bash
industry-scout workflow start INPUT.json
industry-scout workflow gate RUN_DIR --strict
industry-scout workflow brief RUN_DIR
industry-scout workflow append RUN_DIR EVENTS.jsonl
industry-scout workflow next RUN_DIR
```

`workflow start` 和 `workflow next` 都会返回 `gate`，并在不能结束时返回 `next_brief`。如果 `gate.can_finish=false`，继续执行 `next_brief` 指定的任务。

## 证据等级

- S：监管文件、年报、招股书、正式公告、政府数据库
- A：官方统计、海关、政府采购、专利、临床/审批数据库
- B：公司官网、IR deck、业绩会、产品文档、价格页
- C：行业协会、标准组织、会议资料、白皮书、权威媒体
- D：新闻、博客、X、知乎、Reddit、招聘、GitHub、Google Trends
- E：AI 搜索摘要、二手转载、无来源 CAGR、模型推测

规则：

- S/A/B/C 可以进入报告正文。
- D 只能作为 OSINT 线索，必须标记“待验证”。
- E 不能作为结论，只能进入“后续验证任务”。
- 每个关键公司至少需要一条证据证明其处于该行业环节，并至少一条证据证明该环节关键。
- Evidence 必须尽量填写 `claim_type`：`company_existence`、`industry_participation`、`layer_criticality`、`revenue_exposure`、`customer_qualification`。
- `company_existence` 不能支撑核心结论；report-ready 主要依赖后四类证据。

## References 路由

- 行业边界、价值链、利润池：`references/methodology.md`
- 来源选择和查询：`references/source_playbook.md`
- 公司评分：`references/company_scoring.md`
- 估值与 PE：`references/valuation_methodology.md`
- 控制点发现：`references/bottleneck_discovery.md`
- 研究状态机：`references/research_state_machine.md`
- Review：`references/review_checklist.md`
- Confidence：`references/confidence_model.md`

## 可用 CLI

```bash
industry-scout validate examples/example_input.json
industry-scout score examples/example_input.json
industry-scout report examples/example_input.json --output report.md
industry-scout queries "solid state battery" --region global --purpose investment
industry-scout source-plan "AI data center liquid cooling" --region US
industry-scout fetch edgar 0000320193 --limit 5 --output sec_records.json
industry-scout fetch procurement "liquid cooling data center" --limit 5 --output procurement_records.json
industry-scout fetch patents "immersion cooling manifold" --limit 5 --output patent_records.json
industry-scout fetch trade 8419500000 --output trade_records.json
industry-scout fetch news "liquid cooling certified supplier" --output news_leads.json
industry-scout intake sec_records.json --supports-company --output intake.json
industry-scout vector-add intake.json --store .industry_scout/vector_store.jsonl
industry-scout vector-query "certified liquid cooling supplier" --store .industry_scout/vector_store.jsonl
industry-scout review examples/example_input.json
industry-scout confidence examples/example_input.json
industry-scout workflow start examples/example_input.json
industry-scout workflow gate ~/.industry-scout/runs/industrial-inspection-drones --strict
industry-scout workflow brief ~/.industry-scout/runs/industrial-inspection-drones
industry-scout workflow append ~/.industry-scout/runs/industrial-inspection-drones EVENTS.jsonl
industry-scout workflow next ~/.industry-scout/runs/industrial-inspection-drones
```

联网可用时优先使用 `fetch edgar/procurement/patents/trade` 获取 S/A 级来源。`fetch news` 默认只产生 D 级线索记录，不能直接支持结论。

## 工作区边界

- 临时研究输入只能写入 `~/.industry-scout/runs/{run}/` 或 `/tmp`。
- research state 只能写入 `~/.industry-scout/runs/`，除非用户显式指定 `INDUSTRY_SCOUT_HOME` 或 `--output`。
- 本 repo 根目录只放源码、`docs/`、`references/`、`schemas/`、`examples/`、`tests/` 和项目配置。
- 不要在本 repo 创建 `.learnings/`。如果需要记录 agent 自我改进内容，应使用该 skill 自己配置的仓库外存储位置。
- 不要在本 repo 根目录创建临时 `*_input.json`、`events.jsonl`、`input_current.json`、`state.json`、`tasks.json`、`latest_report.md`、`next_actions.md` 或 `rounds/`。

## 禁止事项

- 不输出买入、卖出、目标价或仓位建议。
- 不把 D/E 级信息写成事实结论。
- 不声称已联网检索，除非实际使用了搜索或浏览工具。
- 不硬编码付费数据源。
- 不把公司 logo、合作新闻或客户名单等同于收入证据。
- 不忽略证伪条件。
- 不用新闻、社媒或 AI 摘要抬高 company score 的 evidence strength。
- 不要只因为 PE 低就说便宜。
- 不要只因为 PE 高就说昂贵。
- 不要把周期顶部的低 PE 当成安全。
- 不要把亏损公司的 PE 写成有意义指标。
- 不要把没有来源的 forward EPS 或行业 PE 当作事实。

## 多轮研究状态

需要多轮状态细节时读取 `references/research_state_machine.md`。不要把一次报告当成最终答案。每轮研究都应落盘：

- `base_input.json`：初始输入；
- `events.jsonl`：主数据，append-only 状态变更；
- `input_current.json`：由事件流 materialize 的当前输入缓存；
- `state.json`：研究状态、轮次、置信度；
- `tasks.json`：结构化验证任务；
- `next_actions.md`：给 AI agent/researcher 的下一步证据工作；
- `rounds/round_NNN.md`：该轮报告；
- `rounds/round_NNN.json`：该轮 review 和 confidence 摘要。

当关键验证任务仍然 open，报告最多是 `preliminary`。
报告末尾的后续任务不是“报告没写完”，而是研究状态的一部分。必须区分结论前置条件、置信度提升项、持续监控项和估值补充项。
CLI 不能替代 AI 自动完成证据判断。Agent 必须根据 `workflow brief` 查证并追加事件，再运行 `workflow next`。不要把 `next_actions.md` 直接作为最终回复交给用户，除非遇到真实阻塞。

`exploratory` 或 `preliminary` 是继续研究信号。Agent 不能把“完成 1 轮公开资料研究”当作最终交付，除非用户明确只要求 quick scan、时间/轮次预算已经用完，或下一步任务需要付费、私有、不可访问来源。若仍有 active `conclusion_blocker` task，最终回复必须说明“当前只是研究快照”，并继续执行任务或明确阻塞原因。

默认落盘目录是 `~/.industry-scout/runs/{industry-name-slug}`；可用 `INDUSTRY_SCOUT_HOME` 或 `--output` 覆盖。

## Agent 自动循环

当用户要求“研究一个行业/公司/产业链”时，默认执行闭环：

1. 创建或定位 run 目录。
2. 生成或更新结构化 input JSON。
3. 运行 `industry-scout workflow start INPUT.json`。
4. 运行 `industry-scout workflow gate RUN_DIR --strict`。如果通过，才能进入最终答复。
5. 如果 gate 不通过，运行 `industry-scout workflow brief RUN_DIR`。
6. 按 brief 的 `task`、`suggested_queries`、`acceptance_criteria` 查 S/A/B/C 来源，补 evidence、valuation、reverse_supply_chain 或降级无法验证的 claim。
7. 将结构化变更写成 JSONL 事件，通过 `industry-scout workflow append RUN_DIR EVENTS.jsonl` 追加。
8. 运行 brief 的 `next_command`，也就是 `industry-scout workflow next RUN_DIR`。
9. 重复 4-8，直到 gate 通过或出现真实阻塞。

退出条件：

- `report_confidence = report-ready` 且无 active `conclusion_blocker` task；
- 所有 remaining tasks 都是持续监控项，且不影响本轮核心结论；
- 关键来源不可访问、需要付费数据、需要用户提供私有文件，或用户设置了时间/轮次上限。

强制规则：

- 一轮输出只是 snapshot，不是完整行业研究。
- 如果 `state.status` 是 `exploratory` 或 `preliminary`，Agent 必须继续读取 `next_actions.md` 和 `tasks.json`。
- 如果仍有 active `conclusion_blocker` task，不得说“研究完成”；只能说“第 N 轮快照已生成，正在/需要继续验证”。
- 最终答复前必须运行 `industry-scout workflow gate RUN_DIR --strict`。
- `gate.can_finish=false` 时不得输出最终报告，只能继续执行 `workflow brief` 或说明具体阻塞。
- `gate.can_finish_snapshot=true` 只表示可以输出阶段性快照；`gate.can_finish_final=true` 才表示完整研究可收尾。
- 只有 `gate.can_finish=true` 或明确阻塞时，才可以结束本次研究。

最终回复必须说明：

- 完成了几轮；
- 当前状态是 exploratory / preliminary / report-ready；
- 哪些核心结论已由 S/A/B/C 支撑；
- 哪些任务仍 open，以及它们是否影响核心结论。
