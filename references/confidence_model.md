# Confidence Model

## Claim Confidence

- low：只有 D/E，或只有单一弱来源。
- medium：有 S/A/B/C 之一，但缺少交叉验证。
- high：S/A 与 B/C 或第三方来源交叉验证，且 claim 口径一致。
- unknown：证据缺失或无法判断。

## Company Confidence

关键公司至少需要：

1. 证明公司确实在该行业环节中；
2. 证明该行业环节为什么关键。

两者缺一，company confidence 不能高于 low。

## Report Confidence

- exploratory：线索型研究，不能作为正式报告。
- preliminary：可作为研究底稿，仍需补充来源和复核。
- report-ready：主要 claims 已有交叉验证，D/E 未进入结论，估值和证伪条件齐全。

置信度不代表投资建议，只代表研究结论的证据成熟度。
# Claim Type Gate

Evidence level only measures source quality. It does not prove the evidence supports the right claim.

Use `claim_type` to separate:

- `company_existence`: the company exists, files reports, or is publicly listed.
- `industry_participation`: the company participates in the relevant industry layer.
- `layer_criticality`: the layer is a bottleneck, profit pool, certification gate, or control point.
- `revenue_exposure`: revenue, order, shipment, capacity, production, or operating exposure.
- `customer_qualification`: customer adoption, design-win, qualification, certification, or supplier relationship.

`company_existence` cannot raise a core company conclusion to high confidence. Core confidence should be based on the other four claim types.

