from __future__ import annotations

from .models import ValuationSnapshot


CYCLICAL_INDUSTRIES = {
    "bank",
    "banks",
    "insurance",
    "real estate",
    "property",
    "resources",
    "mining",
    "shipping",
    "semiconductor cycle",
    "memory",
    "steel",
    "coal",
    "commodity",
    "cyclical",
}

PE_LIMITED_INDUSTRIES = {
    "saas",
    "ai",
    "platform",
    "early growth",
    "biotech",
    "software",
}


def calculate_peg(pe: float | None, growth_rate_percent: float | None) -> float | None:
    if pe is None or growth_rate_percent is None or growth_rate_percent <= 0:
        return None
    return round(pe / growth_rate_percent, 2)


def classify_valuation_temperature(
    current_pe: float | None,
    industry_median_pe: float | None,
    historical_pe_percentile: float | None,
) -> str:
    if current_pe is None and historical_pe_percentile is None:
        return "unknown"
    if historical_pe_percentile is not None:
        if historical_pe_percentile >= 90:
            return "extreme"
        if historical_pe_percentile >= 80:
            return "hot"
        if historical_pe_percentile >= 70:
            return "warm"
        if historical_pe_percentile >= 30:
            return "neutral"
        return "cold"
    if current_pe is not None and industry_median_pe and industry_median_pe > 0:
        ratio = current_pe / industry_median_pe
        if ratio >= 2:
            return "hot"
        if ratio >= 1.4:
            return "warm"
        if ratio >= 0.7:
            return "neutral"
        return "cold"
    return "unknown"


def assess_pe_applicability(
    is_profitable: bool,
    industry_type: str | None,
    earnings_quality: str | None = None,
) -> str:
    if not is_profitable:
        return "not_applicable"
    normalized = (industry_type or "").strip().lower()
    if normalized in CYCLICAL_INDUSTRIES:
        return "limited"
    if normalized in PE_LIMITED_INDUSTRIES:
        return "limited"
    if earnings_quality and earnings_quality.strip().lower() in {"poor", "volatile", "one_off", "one-off"}:
        return "limited"
    return "applicable"


def estimate_pe_compression_downside(
    current_pe: float | None,
    target_pe: float | None,
) -> float | None:
    if current_pe is None or target_pe is None or current_pe <= 0:
        return None
    return round(target_pe / current_pe - 1, 4)


def summarize_valuation(snapshot: ValuationSnapshot) -> list[str]:
    notes: list[str] = []
    pe = snapshot.forward_pe if snapshot.forward_pe is not None else snapshot.trailing_pe
    if snapshot.pe_applicability == "not_applicable":
        notes.append("PE 不适用：公司未盈利或利润口径不可解释，应改用收入、现金流、资产或运营指标。")
    elif snapshot.pe_applicability == "limited":
        notes.append("PE 适用性有限：需要结合周期位置、现金流、PB、PS、EV/EBITDA 或 P/FCF 等指标。")
    elif pe is None:
        notes.append("估值数据不足，不能判断 PE 是否高低。")
    else:
        notes.append(f"当前可用 PE 为 {pe:.1f}，应与历史分位、行业中位数和 EPS 增速一起解释。")

    if snapshot.peg_ratio is not None:
        notes.append(f"PEG 约为 {snapshot.peg_ratio:.2f}，只能作为增长匹配度的粗略观察。")
    elif pe is not None and snapshot.eps_growth_forward_1y is not None:
        peg = calculate_peg(pe, snapshot.eps_growth_forward_1y)
        if peg is not None:
            notes.append(f"按 1 年 EPS 增速粗算 PEG 约为 {peg:.2f}。")

    if snapshot.industry_median_pe is not None and pe is not None:
        downside = estimate_pe_compression_downside(pe, snapshot.industry_median_pe)
        if downside is not None:
            notes.append(f"若 PE 移动到行业中位数，理论倍数影响约为 {downside:.1%}；这不是股价预测。")

    notes.extend(snapshot.notes)
    return notes
