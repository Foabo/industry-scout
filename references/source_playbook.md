# 免费信息源手册

## 1. 公司披露

适合回答：公司业务构成、客户风险、竞争对手、收入暴露、资本开支、产能、风险因素。

证据等级：S 级用于年报、招股书、正式公告；B 级用于官网、IR deck、业绩会和产品页。

CLI：

- `industry-scout fetch edgar <CIK> --limit 10 --output sec_records.json`
- `industry-scout intake sec_records.json --supports-company --output intake.json`

常用 query：

- `"{industry}" annual report key suppliers`
- `"{industry}" 10-K competitors risk factors`
- `"{industry}" S-1 customer concentration`
- `"{company}" investor presentation "{industry}"`

注意事项：公司披露可能有营销倾向。客户 logo 不等于收入，需要订单、收入、公告或合同证据支持。

## 2. 官方统计

适合回答：产量、装机、进口、出口、政策、审批、产业规模、地区分布。

证据等级：A 级，部分政府数据库可视为 S 级。

常用 query：

- `"{industry}" official statistics {region}`
- `"{industry}" government database capacity`
- `"{industry}" policy subsidy standard`

注意事项：统计口径可能滞后，需确认日期、地域和定义。

## 3. 海关与贸易

适合回答：跨境供应链、HS code、进出口依赖、供应商集中度、地区替代。

证据等级：A 级用于官方海关数据；D/E 用于二手转载。

CLI：

- `industry-scout fetch trade <HS_CODE> --output trade_records.json`

常用 query：

- `"{industry}" HS code export import`
- `"{product}" customs data supplier`
- `"{product}" import dependence`

注意事项：HS code 可能过粗，不能直接等同于公司收入。

## 4. 专利与技术

适合回答：技术路线、专利持有人、研发方向、潜在替代技术。

证据等级：A 级用于官方专利和审批数据库；C 级用于专利搜索索引、技术白皮书和会议资料。若 connector 退回 Google Patents 索引，必须在官方专利记录中复核后才能升级为 A。

CLI：

- `industry-scout fetch patents "<technology keyword>" --limit 10 --output patent_records.json`

常用 query：

- `"{industry}" patent assignee`
- `"{technology}" patent family company`
- `"{industry}" technical standard certification`

注意事项：专利数量不等于商业化能力，需要订单、认证或产品证据交叉验证。

## 5. 政府采购与招标

适合回答：谁中标、客户需求、采购规格、价格区间、准入条件。

证据等级：A 级用于政府采购数据库和正式招标文件。

CLI：

- `industry-scout fetch procurement "<keyword>" --limit 10 --output procurement_records.json`

常用 query：

- `"{industry}" procurement award supplier`
- `"{industry}" tender awarded supplier`
- `"{industry}" public procurement specification`

注意事项：中标不一定形成大额收入，需查看金额、履约范围和持续性。

## 6. 公司注册

适合回答：子公司、许可、经营范围、工厂地址、控股关系。

证据等级：S/A 级用于政府注册数据库，D 级用于二手公司信息站。

常用 query：

- `"{company}" subsidiary registry`
- `"{industry}" manufacturing license company`
- `"{company}" facility permit`

注意事项：经营范围通常很宽，不能单独证明实际业务收入。

## 7. 新闻/博客/社媒/招聘/GitHub 等信号源

适合回答：早期线索、客户反馈、招聘扩张、开发者采用、技术问题。

证据等级：D 级；AI 摘要或无来源转述为 E 级。

常用 query：

- `"{industry}" hiring manufacturing engineer`
- `"{company}" GitHub SDK integration`
- `"{industry}" Reddit customer complaint`
- `"{industry}" conference presentation supplier`

注意事项：只能作为待验证线索，不得作为正式结论。

CLI：

- `industry-scout fetch news "<keyword>" --output news_leads.json`
- `industry-scout intake news_leads.json --output lead_queue.json`

新闻和社媒结果保持 D 级。AI 搜索摘要、无来源转载和模型推测保持 E 级。它们只能用于生成下一步验证任务，例如“去 EDGAR 查客户集中度”“去专利库查 assignee”“去采购库查中标记录”。

## 本地向量库

适合回答：在本地证据和线索中快速找相似 claim、来源和验证任务。

CLI：

- `industry-scout vector-add intake.json --store .industry_scout/vector_store.jsonl`
- `industry-scout vector-query "certified supplier" --store .industry_scout/vector_store.jsonl`

注意事项：本地向量库只做检索辅助，不改变证据等级。
