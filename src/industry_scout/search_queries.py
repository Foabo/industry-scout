from __future__ import annotations


QUERY_TEMPLATES = {
    "company_filings": [
        '"{industry}" annual report key suppliers',
        '"{industry}" 10-K competitors risk factors',
        '"{industry}" S-1 customer concentration',
        '"{industry}" investor presentation qualification cycle',
    ],
    "official_stats": [
        '"{industry}" official statistics {region}',
        '"{industry}" government database production capacity',
        '"{industry}" policy subsidy standard {region}',
    ],
    "trade_supply_chain": [
        '"{industry}" HS code export import',
        '"{industry}" key suppliers bill of materials',
        '"{industry}" certified supplier',
    ],
    "patent_tech": [
        '"{industry}" patent assignee',
        '"{industry}" technical standard certification',
        '"{industry}" design win qualification',
    ],
    "procurement": [
        '"{industry}" procurement award supplier',
        '"{industry}" tender awarded supplier',
        '"{industry}" public procurement specification',
    ],
    "company_registry": [
        '"{industry}" subsidiary registry',
        '"{industry}" manufacturing license company',
        '"{industry}" certified facility',
    ],
    "signal_sources": [
        '"{industry}" hiring manufacturing engineer',
        '"{industry}" GitHub SDK integration',
        '"{industry}" Reddit customer complaint',
        '"{industry}" conference presentation supplier',
    ],
    "valuation_pe": [
        '"{industry}" trailing PE forward PE',
        '"{industry}" historical PE ratio',
        '"{industry}" valuation multiples peers',
        '"{industry}" EPS estimates forward PE',
        '"{industry}" median PE ratio',
        '"{industry}" valuation multiples Damodaran',
        '"{industry}" 10-K EPS diluted net income',
        '"{industry}" investor presentation adjusted EPS',
        '"{industry}" earnings call margin guidance',
        '"{industry}" 市盈率 历史分位',
        '"{industry}" 滚动市盈率 动态市盈率',
        '"{industry}" 市盈率 中位数',
        '"{industry}" 每股收益 净利润 年报',
        '"{industry}" 业绩预告 净利润',
    ],
}


def generate_queries(industry: str, region: str = "global", purpose: str = "research") -> dict[str, list[str]]:
    replacements = {"industry": industry, "region": region, "purpose": purpose}
    return {
        category: [template.format(**replacements) for template in templates]
        for category, templates in QUERY_TEMPLATES.items()
    }
