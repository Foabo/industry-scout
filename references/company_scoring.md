# 公司评分说明

总分公式：

```text
total_score =
  control_point_score * 0.25
+ exposure_purity_score * 0.20
+ evidence_strength_score * 0.20
+ growth_linkage_score * 0.15
+ catalyst_visibility_score * 0.10
+ financial_quality_score * 0.10
- red_flag_penalty
```

每个分项为 0-5 分。

## control_point_score

- 0 = 普通参与者
- 3 = 有差异化，但可替代
- 5 = 垄断/双寡头/认证周期长/关键瓶颈/替代极难

## exposure_purity_score

- 0 = 业务几乎无关
- 3 = 相关业务明显，但不是主业
- 5 = 高纯度暴露，行业增长直接影响公司收入或利润

## evidence_strength_score

- 0 = 没有证据
- 1 = 只有 E/D 级线索
- 3 = 有 B/C 级证据
- 5 = 有 S/A 级证据，且多来源交叉验证

## growth_linkage_score

- 0 = 行业增长和公司收入关系弱
- 3 = 有一定关系
- 5 = 下游增长会直接带来订单、价格、出货、产能利用率提升

## catalyst_visibility_score

- 0 = 没有明确催化剂
- 3 = 有潜在催化剂
- 5 = 有明确时间点，例如订单、政策、认证、产能、产品发布

## financial_quality_score

- 0 = 财务明显恶化或无法验证
- 3 = 财务一般
- 5 = 毛利、现金流、资产负债表、客户结构较好

## red_flag_penalty

常见红旗：

- 单一客户依赖
- 伪合作或客户 logo 无收入证据
- 频繁融资/增发
- 零收入纯概念
- 技术路线过早
- 被替代风险高
- 财务压力大
- 大市值但不对称不足

## 估值解读

估值解读不直接纳入原始 company_score，形成单独的 valuation assessment。

### valuation_temperature

`cold / neutral / warm / hot / extreme / not_applicable`

当前估值温度，基于历史分位、行业中位数、同行比较。它不是买卖建议。

### valuation_support

`weak / mixed / reasonable / strong / unknown`

当前 PE 是否有增长、利润质量、确定性、行业空间和现金流支撑。

### multiple_rerating_risk

`low / medium / high / unknown`

PE 回落或估值压缩风险。估值压缩风险只表示倍数变化的理论影响，不等于股价预测。

### pe_applicability

`applicable / limited / not_applicable`

PE 是否适合这个行业和公司阶段。亏损公司为 `not_applicable`。强周期行业、银行、保险、地产、资源、航运、半导体周期、内存、钢铁、煤炭，以及 SaaS、AI、平台型公司和早期高成长公司通常为 `limited`，需要辅助 PS、PB、EV/EBITDA、P/FCF、ARR multiple、Rule of 40、NAV 或周期指标。

禁止把 PE 低机械解释为便宜，也禁止把 PE 高机械解释为昂贵。
