from __future__ import annotations

from .models import Evidence


CONCLUSION_LEVELS = {"S", "A", "B", "C"}
LEAD_LEVELS = {"D"}
VERIFY_ONLY_LEVELS = {"E"}

LEVEL_DESCRIPTIONS = {
    "S": "监管文件、年报、招股书、正式公告、政府数据库",
    "A": "官方统计、海关、政府采购、专利、临床/审批数据库",
    "B": "公司官网、IR deck、业绩会、产品文档、价格页",
    "C": "行业协会、标准组织、会议资料、白皮书、权威媒体",
    "D": "新闻、博客、X、知乎、Reddit、招聘、GitHub、Google Trends",
    "E": "AI 搜索摘要、二手转载、无来源 CAGR、模型推测",
}


def classify_evidence_usage(evidence: Evidence) -> str:
    if evidence.evidence_level in CONCLUSION_LEVELS:
        return "可进入报告正文"
    if evidence.evidence_level in LEAD_LEVELS:
        return "OSINT 线索，待验证"
    return "不能作为结论，只能进入后续验证任务"


def strongest_level(evidence_items: list[Evidence]) -> str:
    order = ["S", "A", "B", "C", "D", "E"]
    levels = {item.evidence_level for item in evidence_items}
    for level in order:
        if level in levels:
            return level
    return "E"
