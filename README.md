# Industry Scout

`industry-scout` 是一个 Agent Skill 和轻量 Python CLI，用于快速理解行业、拆解价值链、发现关键控制点公司，并生成带证据等级的行业研究报告草稿。

它不提供投资建议，不内置付费数据源。第二阶段加入了免费/公开来源连接器和本地证据检索，但报告质量仍取决于输入证据和人工复核。

## 定位

`industry-scout` 的定位是 AI Agent 的行业研究工作流控制工具。Skill 负责触发和操作纪律，AI 负责搜索、阅读、判断和写作，Python CLI 负责结构化数据、证据闸门、任务状态、评分、review、confidence、报告生成和多轮快照。

它的核心价值是防止行业研究停在第一轮文本总结：最终答复前应运行 `workflow gate`，gate 不通过时继续执行 `workflow brief` 给出的验证任务，直到达到 `report-ready` 或出现明确阻塞。

更多设计说明见：

- `docs/positioning.md`
- `docs/architecture.md`

研究方法论和 Prompt 型资料集中放在 `references/`，包括行业研究方法、来源手册、评分、估值、review、confidence 和多轮状态机说明。

## 安装

```bash
cd industry-scout
python -m pip install -e .
```

开发测试：

```bash
python -m pip install -e ".[dev]"
python -m pytest
```

## CLI 使用

```bash
industry-scout validate examples/example_input.json
industry-scout score examples/example_input.json
industry-scout report examples/example_input.json --output report.md
industry-scout queries "solid state battery" --region global --purpose investment
```

第二阶段来源接入：

```bash
industry-scout source-plan "AI data center liquid cooling" --region US --purpose investment
industry-scout fetch edgar 0000320193 --limit 5 --output sec_records.json
industry-scout fetch procurement "liquid cooling data center" --limit 5 --output procurement_records.json
industry-scout fetch patents "immersion cooling manifold" --limit 5 --output patent_records.json
industry-scout fetch trade 8419500000 --output trade_records.json
industry-scout fetch news "liquid cooling certified supplier" --output news_leads.json
industry-scout intake sec_records.json --supports-company --output intake.json
industry-scout vector-add intake.json --store .industry_scout/vector_store.jsonl
industry-scout vector-query "certified supplier" --store .industry_scout/vector_store.jsonl
industry-scout review examples/example_input.json
industry-scout confidence examples/example_input.json
```

多轮研究：

```bash
industry-scout workflow start examples/example_input.json
industry-scout workflow gate ~/.industry-scout/runs/industrial-inspection-drones --strict
industry-scout workflow brief ~/.industry-scout/runs/industrial-inspection-drones
industry-scout workflow append ~/.industry-scout/runs/industrial-inspection-drones events_round_002.jsonl
industry-scout workflow next ~/.industry-scout/runs/industrial-inspection-drones
```

默认研究目录是 `~/.industry-scout/runs/{industry-name-slug}`。可以用环境变量 `INDUSTRY_SCOUT_HOME` 改默认根目录，也可以用 `--output` 指定单次 run 目录。

每轮会写入：

```text
base_input.json
events.jsonl
input_current.json
state.json
tasks.json
latest_report.md
next_actions.md
rounds/round_001.md
rounds/round_001.json
```

`events.jsonl` 是主数据，采用 append-only 状态变更。`input_current.json` 是工具从 `base_input.json + events.jsonl` 自动生成的当前状态缓存。`workflow gate` 是收尾闸门：如果 `can_finish=false`，Agent 或研究者应运行 `workflow brief`，按返回的任务包补充 S/A/B/C 证据，追加 JSONL 事件，再运行 `workflow next`。

`fetch news` 默认只生成 D 级线索。新闻、社媒、招聘和 AI 摘要必须先升级为 S/A/B/C 证据，才能进入正式结论。

## 工作区边界

运行态文件不应写入 repo 根目录：

- 临时研究输入写入 `~/.industry-scout/runs/{run}/` 或 `/tmp`。
- research state 写入 `~/.industry-scout/runs/`。
- repo 根目录只放源码、`docs/`、`references/`、`schemas/`、`examples/`、`tests/` 和项目配置。
- `.learnings/` 不允许写入本 repo。

根目录里的 `*_input.json`、`events.jsonl`、`input_current.json`、`state.json`、`tasks.json`、`latest_report.md`、`next_actions.md` 和 `rounds/` 都应视为误放的运行产物。

## 输入 JSON 示例

```json
{
  "industry_name": "Industrial Inspection Drones",
  "region": "global",
  "value_chain_layers": [],
  "key_companies": [],
  "overlooked_companies": [],
  "evidence_appendix": [],
  "catalysts": [],
  "risks": [],
  "disconfirming_evidence": [],
  "next_steps": []
}
```

完整示例见 `examples/example_input.json`。

## 输出报告

报告固定生成以下章节：

1. 一句话结论
2. 行业边界
3. 为什么现在重要
4. 价值链分层
5. 利润池与关键控制点
6. 关键公司地图
7. 潜在被忽略公司/环节
8. 催化剂
9. 风险与证伪条件
10. 证据附录
11. 后续验证与监控任务
12. 结构化验证任务（research loop 快照中生成）

示例输出见 `examples/example_report.md`。也可以运行：

```bash
industry-scout report examples/example_input.json --output report.md
```

## 证据等级

- S：监管文件、年报、招股书、正式公告、政府数据库
- A：官方统计、海关、政府采购、专利、临床/审批数据库
- B：公司官网、IR deck、业绩会、产品文档、价格页
- C：行业协会、标准组织、会议资料、白皮书、权威媒体
- D：新闻、博客、X、知乎、Reddit、招聘、GitHub、Google Trends
- E：AI 搜索摘要、二手转载、无来源 CAGR、模型推测

S/A/B/C 可以进入报告正文。D 只能作为待验证 OSINT 线索。E 不能作为结论，只能进入后续验证任务。

证据还应尽量标注 `claim_type`：

- `company_existence`：只能证明公司存在或有公开披露主体，不能支撑行业暴露结论。
- `industry_participation`：证明公司确实参与该行业环节。
- `layer_criticality`：证明该环节是利润池、瓶颈、认证或控制点。
- `revenue_exposure`：证明收入、订单、出货、产能或经营暴露。
- `customer_qualification`：证明客户导入、design-win、qualification、认证或供应关系。

报告置信度主要依赖后四类证据。SEC filing index、上市状态、普通公司介绍等 `company_existence` 证据不能单独抬高核心结论置信度。

## Valuation and PE Interpretation

PE 是市场愿意为 1 元利润支付多少价格。报告使用以下框架解释估值：

```text
股价 = EPS × PE
股价变化 ≈ EPS 变化 × PE 变化
```

报告会尝试区分股价变化来自 EPS 增长还是 PE 扩张，并检查当前 PE 与公司历史区间、行业 PE 中位数、同行分布和未来 EPS 增速是否匹配。

行业 PE 中位数通常比均值更稳健。PE 对亏损公司、强周期行业、早期成长公司可能失效。银行、保险、地产、资源、航运、半导体周期、内存、钢铁、煤炭等行业需要辅助 PB、EV/EBITDA、NAV、单位利润和周期位置。SaaS、AI、平台型公司和早期高成长公司可能需要 PS、ARR multiple、Rule of 40、FCF margin 等指标辅助。

本项目不会给买卖建议。估值输出依赖用户输入或外部数据源，不能凭空生成真实 PE、forward EPS、历史分位或行业中位数。

## Research Quality

当前版本包含：

- `references/research_protocol.md`：多角色研究流程。
- `references/review_checklist.md`：最终审稿清单。
- `references/confidence_model.md`：claim、company、report 置信度规则。
- `references/bottleneck_discovery.md`：从下游需求锚点逆向发现供应链控制点。
- `references/research_state_machine.md`：持久化多轮研究状态。
- `events.jsonl`：append-only 研究状态变更主数据。
- `workflow gate/brief/append/next`：事件流驱动的多轮研究控制。
- `industry-scout review`：运行 review gate。
- `industry-scout confidence`：输出报告和关键公司置信度。

## 第二阶段来源连接器

| Connector | 输入 | 证据等级 | 用途 |
|---|---|---|---|
| `edgar` | CIK | S | SEC filings、年报、风险因素、客户集中度 |
| `procurement` | keyword | A | USAspending 政府采购和供应商证据 |
| `patents` | keyword | A/C | PatentsView 官方数据优先；不可用时退回专利搜索索引并降级为 C |
| `trade` | HS code | A | US Census 海关/贸易统计 |
| `news` | keyword | D | 新闻/搜索线索，只能入验证队列 |

所有连接器使用 Python 标准库 HTTP，不需要付费 SDK。不同公共 API 的稳定性和限流政策可能变化，失败时应保留 query 和待验证事项。

## 局限性

- 本项目不内置付费数据源。
- 公共 API 的覆盖范围、限流和字段格式可能变化。
- 输出报告质量取决于输入证据。
- 不提供投资建议。
- D/E 级信息不能作为正式结论。

## 安全说明

`industry-scout` 只整理用户提供的结构化输入，不抓取网页，不调用外部 API，不执行交易建议。报告应被视为研究草稿，所有关键判断都需要用 S/A/B/C 证据验证。
