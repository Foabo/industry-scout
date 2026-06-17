from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


EVIDENCE_LEVELS = {"S", "A", "B", "C", "D", "E"}
CONFIDENCE_LEVELS = {"low", "medium", "high", "unknown"}
EVIDENCE_CLAIM_TYPES = {
    "unknown",
    "company_existence",
    "industry_participation",
    "layer_criticality",
    "revenue_exposure",
    "customer_qualification",
}


@dataclass
class Evidence:
    id: str
    claim: str
    source_title: str
    source_url: str
    source_type: str
    evidence_level: str
    as_of_date: str
    supports_company: bool
    supports_industry_layer: bool
    notes: str = ""
    claim_confidence: str = "unknown"
    claim_type: str = "unknown"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Evidence":
        level = str(data.get("evidence_level", "")).upper()
        if level not in EVIDENCE_LEVELS:
            raise ValueError(f"Invalid evidence_level: {level}")
        claim_type = str(data.get("claim_type", "unknown"))
        if claim_type not in EVIDENCE_CLAIM_TYPES:
            raise ValueError(f"Invalid claim_type: {claim_type}")
        return cls(
            id=str(data["id"]),
            claim=str(data["claim"]),
            source_title=str(data["source_title"]),
            source_url=str(data.get("source_url", "")),
            source_type=str(data["source_type"]),
            evidence_level=level,
            as_of_date=str(data.get("as_of_date", "")),
            supports_company=bool(data.get("supports_company", False)),
            supports_industry_layer=bool(data.get("supports_industry_layer", False)),
            notes=str(data.get("notes", "")),
            claim_confidence=str(data.get("claim_confidence", "unknown")),
            claim_type=claim_type,
        )


@dataclass
class SourceRecord:
    id: str
    title: str
    url: str
    source_type: str
    evidence_level: str
    claim: str
    category: str
    as_of_date: str = ""
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "SourceRecord":
        level = str(data.get("evidence_level", "")).upper()
        if level not in EVIDENCE_LEVELS:
            raise ValueError(f"Invalid evidence_level: {level}")
        return cls(
            id=str(data["id"]),
            title=str(data["title"]),
            url=str(data.get("url", "")),
            source_type=str(data["source_type"]),
            evidence_level=level,
            claim=str(data.get("claim", "")),
            category=str(data.get("category", "")),
            as_of_date=str(data.get("as_of_date", "")),
            raw=dict(data.get("raw", {})),
        )

    def to_evidence(
        self,
        *,
        supports_company: bool = False,
        supports_industry_layer: bool = False,
        notes: str = "",
    ) -> Evidence:
        return Evidence(
            id=self.id,
            claim=self.claim or self.title,
            source_title=self.title,
            source_url=self.url,
            source_type=self.source_type,
            evidence_level=self.evidence_level,
            as_of_date=self.as_of_date,
            supports_company=supports_company,
            supports_industry_layer=supports_industry_layer,
            notes=notes,
            claim_confidence="unknown",
            claim_type="unknown",
        )


@dataclass
class ValuationSnapshot:
    company_name: str
    ticker: str | None = None
    metric_date: str | None = None
    trailing_pe: float | None = None
    forward_pe: float | None = None
    industry_median_pe: float | None = None
    peer_median_pe: float | None = None
    historical_pe_median: float | None = None
    historical_pe_percentile: float | None = None
    eps_growth_ttm: float | None = None
    eps_growth_forward_1y: float | None = None
    eps_growth_forward_3y: float | None = None
    peg_ratio: float | None = None
    pe_applicability: str = "unknown"
    valuation_temperature: str = "unknown"
    valuation_support: str = "unknown"
    multiple_rerating_risk: str = "unknown"
    notes: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ValuationSnapshot":
        def optional_float(key: str) -> float | None:
            value = data.get(key)
            if value is None or value == "":
                return None
            return float(value)

        return cls(
            company_name=str(data["company_name"]),
            ticker=str(data.get("ticker")) if data.get("ticker") is not None else None,
            metric_date=str(data.get("metric_date")) if data.get("metric_date") is not None else None,
            trailing_pe=optional_float("trailing_pe"),
            forward_pe=optional_float("forward_pe"),
            industry_median_pe=optional_float("industry_median_pe"),
            peer_median_pe=optional_float("peer_median_pe"),
            historical_pe_median=optional_float("historical_pe_median"),
            historical_pe_percentile=optional_float("historical_pe_percentile"),
            eps_growth_ttm=optional_float("eps_growth_ttm"),
            eps_growth_forward_1y=optional_float("eps_growth_forward_1y"),
            eps_growth_forward_3y=optional_float("eps_growth_forward_3y"),
            peg_ratio=optional_float("peg_ratio"),
            pe_applicability=str(data.get("pe_applicability", "unknown")),
            valuation_temperature=str(data.get("valuation_temperature", "unknown")),
            valuation_support=str(data.get("valuation_support", "unknown")),
            multiple_rerating_risk=str(data.get("multiple_rerating_risk", "unknown")),
            notes=[str(item) for item in data.get("notes", [])],
            evidence_ids=[str(item) for item in data.get("evidence_ids", [])],
        )


@dataclass
class CompanyCandidate:
    name: str
    ticker: str
    exchange: str
    country: str
    company_type: str
    industry_layer: str
    why_it_matters: str
    evidence_ids: list[str]
    control_point_score: float = 0
    exposure_purity_score: float = 0
    evidence_strength_score: float = 0
    growth_linkage_score: float = 0
    catalyst_visibility_score: float = 0
    financial_quality_score: float = 0
    red_flag_penalty: float = 0
    total_score: float = 0
    red_flags: list[str] = field(default_factory=list)
    next_verification_steps: list[str] = field(default_factory=list)
    confidence_level: str = "unknown"
    confidence_notes: list[str] = field(default_factory=list)
    valuation: ValuationSnapshot | None = None
    demand_anchor: str = ""
    reverse_supply_chain: list[str] = field(default_factory=list)
    bottleneck_tests: list[str] = field(default_factory=list)
    disqualifiers: list[str] = field(default_factory=list)
    discovery_status: str = "unknown"

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "CompanyCandidate":
        return cls(
            name=str(data["name"]),
            ticker=str(data.get("ticker", "")),
            exchange=str(data.get("exchange", "")),
            country=str(data.get("country", "")),
            company_type=str(data.get("company_type", "")),
            industry_layer=str(data.get("industry_layer", "")),
            why_it_matters=str(data.get("why_it_matters", "")),
            evidence_ids=[str(item) for item in data.get("evidence_ids", [])],
            control_point_score=float(data.get("control_point_score", 0)),
            exposure_purity_score=float(data.get("exposure_purity_score", 0)),
            evidence_strength_score=float(data.get("evidence_strength_score", 0)),
            growth_linkage_score=float(data.get("growth_linkage_score", 0)),
            catalyst_visibility_score=float(data.get("catalyst_visibility_score", 0)),
            financial_quality_score=float(data.get("financial_quality_score", 0)),
            red_flag_penalty=float(data.get("red_flag_penalty", 0)),
            total_score=float(data.get("total_score", 0)),
            red_flags=[str(item) for item in data.get("red_flags", [])],
            next_verification_steps=[str(item) for item in data.get("next_verification_steps", [])],
            confidence_level=str(data.get("confidence_level", "unknown")),
            confidence_notes=[str(item) for item in data.get("confidence_notes", [])],
            valuation=ValuationSnapshot.from_dict(data["valuation"]) if data.get("valuation") else None,
            demand_anchor=str(data.get("demand_anchor", "")),
            reverse_supply_chain=[str(item) for item in data.get("reverse_supply_chain", [])],
            bottleneck_tests=[str(item) for item in data.get("bottleneck_tests", [])],
            disqualifiers=[str(item) for item in data.get("disqualifiers", [])],
            discovery_status=str(data.get("discovery_status", "unknown")),
        )


@dataclass
class IndustryLayer:
    name: str
    description: str
    who_pays: str
    key_cost_drivers: list[str]
    profit_pool: str
    bottleneck_strength: str
    representative_companies: list[str]
    evidence_ids: list[str]

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IndustryLayer":
        return cls(
            name=str(data["name"]),
            description=str(data.get("description", "")),
            who_pays=str(data.get("who_pays", "")),
            key_cost_drivers=[str(item) for item in data.get("key_cost_drivers", [])],
            profit_pool=str(data.get("profit_pool", "")),
            bottleneck_strength=str(data.get("bottleneck_strength", "")),
            representative_companies=[str(item) for item in data.get("representative_companies", [])],
            evidence_ids=[str(item) for item in data.get("evidence_ids", [])],
        )


@dataclass
class IndustryReport:
    industry_name: str
    scope: str
    region: str
    time_horizon: str
    research_purpose: str
    one_sentence_thesis: str
    industry_definition: str
    why_now: str
    value_chain_layers: list[IndustryLayer]
    key_companies: list[CompanyCandidate]
    overlooked_companies: list[CompanyCandidate]
    catalysts: list[str]
    risks: list[str]
    disconfirming_evidence: list[str]
    evidence_appendix: list[Evidence]
    next_steps: list[str]
    valuation_snapshots: list[ValuationSnapshot] = field(default_factory=list)
    report_confidence: str = "unknown"
    confidence_notes: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "IndustryReport":
        return cls(
            industry_name=str(data["industry_name"]),
            scope=str(data.get("scope", "")),
            region=str(data.get("region", "")),
            time_horizon=str(data.get("time_horizon", "")),
            research_purpose=str(data.get("research_purpose", "")),
            one_sentence_thesis=str(data.get("one_sentence_thesis", "")),
            industry_definition=str(data.get("industry_definition", "")),
            why_now=str(data.get("why_now", "")),
            value_chain_layers=[IndustryLayer.from_dict(item) for item in data.get("value_chain_layers", [])],
            key_companies=[CompanyCandidate.from_dict(item) for item in data.get("key_companies", [])],
            overlooked_companies=[CompanyCandidate.from_dict(item) for item in data.get("overlooked_companies", [])],
            catalysts=[str(item) for item in data.get("catalysts", [])],
            risks=[str(item) for item in data.get("risks", [])],
            disconfirming_evidence=[str(item) for item in data.get("disconfirming_evidence", [])],
            evidence_appendix=[Evidence.from_dict(item) for item in data.get("evidence_appendix", [])],
            next_steps=[str(item) for item in data.get("next_steps", [])],
            valuation_snapshots=[ValuationSnapshot.from_dict(item) for item in data.get("valuation_snapshots", [])],
            report_confidence=str(data.get("report_confidence", "unknown")),
            confidence_notes=[str(item) for item in data.get("confidence_notes", [])],
        )
