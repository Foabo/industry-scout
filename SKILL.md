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

## 工作流

1. Scope Gate：确认行业、地域、目的、时间尺度。
2. Industry Definition：定义行业边界，排除相邻但不同的市场。
3. Value Chain Mapping：拆价值链，说明每层谁付钱、成本驱动和代表公司。
4. Reverse Chain Mapping：从下游需求锚点出发，多跳上溯到系统、部件、器件、工艺、材料、认证或标准。
5. Bottleneck Detection：寻找利润池、认证、标准、供给瓶颈、长验证周期和难替代环节；继续钻到“卡点中的卡点”。
6. Company Discovery：寻找显性龙头、隐性冠军、卡点公司、标准/认证控制者、铲子公司、上市映射公司、关键非上市公司；标注 discovery_status。
7. Source Plan：按 S/A/B/C 优先级查证，先查 EDGAR/公司公告、政府统计与采购、专利、海关/贸易、标准组织和公司披露。
8. Evidence Intake：D 级新闻/社媒/招聘/GitHub 只能进线索池；E 级 AI 摘要和二手转载只能进验证队列。
9. Evidence Grading：给每个 claim 标证据等级，避免把低质量线索写成结论。
10. Company Scoring：按控制点、暴露纯度、证据强度、增长关联、催化剂、财务质量评分，并扣除红旗。
11. Valuation Context：估值与 PE 解读。盈利公司尽量解释当前 PE、Forward PE、历史区间、行业中位数、同行差异、EPS 增速、估值扩张或压缩风险；PE 不适用时说明原因并选替代指标。
12. Confidence Gate：给 claim、company、report 标置信度，说明研究是 exploratory、preliminary 还是 report-ready。
13. Report Generation：生成固定结构的行业研究报告。
14. Anti-Bias Review：先写风险，再写乐观情景；每个 thesis 必须有证伪条件。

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

## 输出模板

使用 `report_template.md` 的章节结构。报告必须明确区分：

- 事实
- 公司声称
- 第三方事实
- OSINT 线索
- 需要继续验证

关键公司必须尽量给出：

- 下游需求锚点；
- 逆向供应链链路；
- 控制点测试；
- discovery_status；
- 红旗或降级项。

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
industry-scout workflow brief ~/.industry-scout/runs/industrial-inspection-drones
industry-scout workflow next ~/.industry-scout/runs/industrial-inspection-drones --input ~/.industry-scout/runs/industrial-inspection-drones/input_round_002.json
industry-scout workflow gate ~/.industry-scout/runs/industrial-inspection-drones --strict
industry-scout research-start examples/example_input.json
industry-scout research-run examples/example_input.json
industry-scout research-status ~/.industry-scout/runs/industrial-inspection-drones
industry-scout research-next ~/.industry-scout/runs/industrial-inspection-drones --input examples/example_input.json
industry-scout task-update ~/.industry-scout/runs/industrial-inspection-drones vt-001 --status done --note "verified in 10-K"
```

联网可用时优先使用 `fetch edgar/procurement/patents/trade` 获取 S/A 级来源。`fetch news` 默认只产生 D 级线索记录，不能直接支持结论。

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

## 估值与 PE 解读

需要详细估值方法时读取 `references/valuation_methodology.md`。基础公式：

```text
股价 = EPS × PE
股价变化 ≈ EPS 变化 × PE 变化
```

PE 不是孤立的便宜/昂贵标签，必须结合利润增速、增长持续性、行业空间、利润质量、现金流质量、商业模式、竞争格局、利率环境、周期位置、公司历史估值区间、行业中位数和同行分布解释。

## 控制点发现

需要控制点发现方法时读取 `references/bottleneck_discovery.md`。核心要求：

- 先找下游需求锚点，再找公司；
- 至少做两跳逆向链；
- OSINT 关系可以作为线索，但不能当作事实结论；
- 发现状态分为 `known_leader / under_mapped / speculative / disqualified / unknown`；
- reviewer 必须检查是否把普通龙头误判为控制点。

## 多轮研究状态

需要多轮状态细节时读取 `references/research_state_machine.md`。不要把一次报告当成最终答案。每轮研究都应落盘：

- `state.json`：研究状态、轮次、置信度；
- `tasks.json`：结构化验证任务；
- `next_actions.md`：给 AI agent/researcher 的下一步证据工作；
- `rounds/round_NNN.md`：该轮报告；
- `rounds/round_NNN.json`：该轮 review 和 confidence 摘要。

当关键验证任务仍然 open，报告最多是 `preliminary`。
报告末尾的后续任务不是“报告没写完”，而是研究状态的一部分。必须区分结论前置条件、置信度提升项、持续监控项和估值补充项。
CLI 不能替代 AI 自动完成证据判断。`research-run` 会运行到 open verification tasks 后暂停；作为 Agent Skill 使用时，Agent 必须继续执行 `next_actions.md`，更新证据和输入 JSON，再运行 `research-next`。不要把 `next_actions.md` 直接作为最终回复交给用户，除非遇到真实阻塞。

`exploratory` 或 `preliminary` 是继续研究信号。Agent 不能把“完成 1 轮公开资料研究”当作最终交付，除非用户明确只要求 quick scan、时间/轮次预算已经用完，或下一步任务需要付费、私有、不可访问来源。若仍有 high priority open task，最终回复必须说明“当前只是研究快照”，并继续执行任务或明确阻塞原因。

默认落盘目录是 `~/.industry-scout/runs/{industry-name-slug}`；可用 `INDUSTRY_SCOUT_HOME` 或 `--output` 覆盖。

## Agent 自动循环

当用户要求“研究一个行业/公司/产业链”时，默认执行闭环：

1. 创建或定位 run 目录。
2. 生成或更新结构化 input JSON。
3. 运行 `industry-scout workflow start INPUT.json`。
4. 运行 `industry-scout workflow gate RUN_DIR --strict`。如果通过，才能进入最终答复。
5. 如果 gate 不通过，运行 `industry-scout workflow brief RUN_DIR`。
6. 按 brief 的 `task`、`suggested_queries`、`acceptance_criteria` 查 S/A/B/C 来源，补 evidence、valuation、reverse_supply_chain 或降级无法验证的 claim。
7. 把更新后的结构化输入写到 brief 的 `write_back_path`。
8. 运行 brief 的 `next_command`，也就是 `industry-scout workflow next RUN_DIR --input UPDATED_INPUT.json`。
9. 重复 4-8，直到 gate 通过或出现真实阻塞。

退出条件：

- `report_confidence = report-ready` 且无 high priority open task；
- 所有 remaining tasks 都是持续监控项，且不影响本轮核心结论；
- 关键来源不可访问、需要付费数据、需要用户提供私有文件，或用户设置了时间/轮次上限。

强制规则：

- 一轮输出只是 snapshot，不是完整行业研究。
- 如果 `state.status` 是 `exploratory` 或 `preliminary`，Agent 必须继续读取 `next_actions.md` 和 `tasks.json`。
- 如果仍有 high priority open task，不得说“研究完成”；只能说“第 N 轮快照已生成，正在/需要继续验证”。
- 最终答复前必须运行 `industry-scout workflow gate RUN_DIR --strict`。
- `gate.can_finish=false` 时不得输出最终报告，只能继续执行 `workflow brief` 或说明具体阻塞。
- 只有 `gate.can_finish=true` 或明确阻塞时，才可以结束本次研究。

最终回复必须说明：

- 完成了几轮；
- 当前状态是 exploratory / preliminary / report-ready；
- 哪些核心结论已由 S/A/B/C 支撑；
- 哪些任务仍 open，以及它们是否影响核心结论。
