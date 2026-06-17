# Industry Scout Architecture

`industry-scout` 由三部分组成：Skill、CLI Tool、AI Agent。三者共同完成研究工作流。

## 当前项目结构

```text
industry-scout/
  SKILL.md                    # Agent 入口和操作纪律
  README.md                   # 用户安装、命令和项目说明
  docs/
    positioning.md            # 工具定位和边界
    architecture.md           # 架构和工作流说明
  references/
    methodology.md            # 行业研究方法论
    source_playbook.md        # 免费来源手册
    company_scoring.md        # 公司评分说明
    valuation_methodology.md  # PE 和估值方法论
    research_state_machine.md # 多轮研究状态机
    research_protocol.md      # 多角色研究流程
    review_checklist.md       # review 清单
    confidence_model.md       # 置信度规则
    bottleneck_discovery.md   # 控制点发现方法
  src/industry_scout/
    cli.py                    # 命令入口
    models.py                 # 结构化数据模型
    evidence.py               # 证据等级和用法
    scoring.py                # 公司评分
    valuation.py              # PE 和估值函数
    review.py                 # 研究质量检查
    confidence.py             # 置信度评估
    events.py                 # append-only 事件流和 materializer
    research_loop.py          # workflow、gate、brief、round snapshot
    report.py                 # Markdown 报告生成
    sources.py                # 免费公开来源连接器
    intake.py                 # 来源记录进入证据/线索/验证队列
    vector_store.py           # 本地轻量检索
  tests/
```

## 组件边界

### SKILL.md

Skill 是 Agent 的使用说明。它回答：

- 什么时候触发这个能力。
- 默认研究范围是什么。
- 应该先运行哪个命令。
- 最终答复前必须做什么检查。
- 哪些输出禁止出现。

Skill 不承担：

- 保存研究状态。
- 计算分数。
- 判定 gate 是否通过。
- 管理任务状态。
- 生成稳定 JSON。

### CLI Tool

CLI 是工作流控制层。它回答：

- 当前研究处于哪一轮。
- 还有哪些任务未完成。
- 哪些任务阻塞最终结论。
- 下一步 Agent 应该处理哪个任务。
- 这轮报告是否允许作为最终报告。
- 每轮产物写到哪里。

核心命令：

```bash
industry-scout workflow start INPUT.json
industry-scout workflow gate RUN_DIR --strict
industry-scout workflow brief RUN_DIR
industry-scout workflow append RUN_DIR EVENTS.jsonl
industry-scout workflow next RUN_DIR
```

### AI Agent

AI 是研究执行者。它回答：

- 这个行业怎么定义。
- 哪些环节是利润池或瓶颈。
- 某条证据是否真正支持 claim。
- 某家公司是否只是龙头，还是控制点公司。
- 估值是否由增长、利润质量和确定性支撑。
- 哪些结论需要降级或证伪。

AI 必须把判断写回结构化输入，不能只在聊天中解释。

## Workflow

标准循环：

```text
1. Agent 生成或更新 INPUT.json
2. Tool: workflow start
3. Tool: workflow gate
4. 如果 can_finish=false，Tool: workflow brief
5. Agent 按 brief 查证、判断、生成 JSONL 事件
6. Tool: workflow append
7. Tool: workflow next
8. 回到 workflow gate
```

`workflow gate` 是收尾闸门。它返回：

```json
{
  "can_finish": false,
  "reason": "conclusion_blocker_open",
  "blocking_tasks": [],
  "next_command": "industry-scout workflow brief RUN_DIR"
}
```

`workflow brief` 是 Agent 执行包。它返回：

```json
{
  "task": {
    "id": "vt-005",
    "task_type": "conclusion_blocker",
    "question": "验证关键客户收入是否来自该行业。"
  },
  "required_source_levels": ["S", "A", "B", "C"],
  "suggested_queries": [],
  "acceptance_criteria": [],
  "append_path": ".../events.jsonl",
  "append_command": "industry-scout workflow append RUN_DIR EVENTS.jsonl",
  "next_command": "industry-scout workflow next RUN_DIR"
}
```

## 任务类型

`VerificationTask.task_type` 决定任务对最终报告的影响：

- `conclusion_blocker`：阻塞最终结论。未完成时不能输出 report-ready。
- `evidence_upgrade`：提高证据质量或交叉验证。
- `valuation_gap`：补估值、PE、EPS、同行或历史分位数据。
- `monitoring`：后续跟踪项，不一定阻塞当前结论。

这个字段是工具边界的重要部分。它把“必须继续验证”和“可以后续监控”分开。

`priority` 只决定处理顺序，不决定能不能最终收尾。`workflow gate` 只把 active `conclusion_blocker` 作为 final blocker。

## 证据 Claim Type

Evidence 除了证据等级，还应标注 `claim_type`：

- `company_existence`：公司存在、上市主体、普通披露文件。
- `industry_participation`：公司确实处于相关行业环节。
- `layer_criticality`：该环节为什么关键。
- `revenue_exposure`：收入、订单、出货、产能或经营暴露。
- `customer_qualification`：客户导入、design-win、qualification、认证或供应关系。

报告和公司置信度只允许 `industry_participation`、`layer_criticality`、`revenue_exposure`、`customer_qualification` 支撑核心结论。`company_existence` 不能证明行业暴露强度。

## 持久化目录

默认目录：

```text
~/.industry-scout/runs/{industry-name-slug}/
```

关键文件：

```text
state.json              # 研究状态、轮次、置信度
base_input.json         # 初始输入
events.jsonl            # append-only 主数据
input_current.json      # materialized 当前输入缓存
tasks.json              # 结构化验证任务
latest_report.md        # 最新报告快照
next_actions.md         # 人类可读下一步任务
rounds/round_001.md     # 每轮报告快照
rounds/round_001.json   # 每轮 review/confidence 摘要
```

这些文件让研究可以跨会话、跨 Agent 继续。

## 工作区边界

仓库和运行状态必须分开。固定边界如下：

- 临时研究输入：写入 `~/.industry-scout/runs/{run}/` 或 `/tmp`。
- research state：写入 `~/.industry-scout/runs/`。
- repo 根目录：只放源码、`docs/`、`references/`、`schemas/`、`examples/`、`tests/` 和项目配置。
- `.learnings/`：不允许写入本 repo。

原因很简单：研究输入、事件流、快照和 agent 自我改进记录都是运行态产物。如果它们落到项目根目录，会污染版本控制，也会让 Agent 误把一次研究的临时材料当成项目示例或默认输入。

Agent 或脚本需要创建临时 input 时，应使用：

```text
~/.industry-scout/runs/{run}/input_seed.json
/tmp/industry-scout-*.json
```

不应在 repo 根目录创建：

```text
*_input.json
events.jsonl
input_current.json
state.json
tasks.json
latest_report.md
next_actions.md
rounds/
.learnings/
```

## 为什么不把一切写进工具

工具应该避免写死行业判断。原因：

- 行业边界会随地域、时间尺度和研究目的变化。
- 控制点往往需要跨来源语义判断。
- 同一证据可能支持不同强度的 claim。
- 估值解释依赖周期位置、利润质量和同行结构。
- 公开资料经常有缺口，需要 AI 判断是否阻塞。

工具应该保存结构、执行闸门、生成任务和检查一致性。AI 应该完成资料阅读和判断。

## 为什么不只用 Skill

Skill 的内容会进入上下文窗口，长方法论会挤占研究材料空间。详细研究方法应放在 `references/`，由 Agent 按需读取。Skill 也不能稳定执行状态转移、评分和文件落盘。

因此设计上采用：

- Skill：薄入口和操作纪律。
- CLI Tool：状态机和可执行检查。
- AI：研究判断和证据解读。

## 当前架构的薄弱点

当前版本已经有 gate 和 brief，但仍有改进空间：

- `workflow brief` 只生成执行包，不自动抓取所有来源。
- Agent 需要生成结构化 JSONL 事件。
- 部分 source connector 只是第一版公共 API 接入。
- 文档仍偏多，后续应把 Skill 保持更薄，把详细方法论移动到 `docs/` 或 references。
- 没有严格的输入 patch 机制，更新 JSON 仍依赖 Agent 编辑能力。

这些限制不影响当前定位：先把研究流程控制住，再逐步增强来源接入和写回机制。
