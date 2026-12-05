"""Validated data contracts exchanged by the workflow agents."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any
from urllib.parse import urlparse


class ContractError(ValueError):
    """Raised when an agent response does not satisfy its output contract."""


def _text(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{field_name} must be a non-empty string.")
    return value.strip()


def _string_list(value: Any, field_name: str, *, minimum: int = 0) -> list[str]:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ContractError(f"{field_name} must be a list of strings.")
    result = [item.strip() for item in value if item.strip()]
    if len(result) < minimum:
        raise ContractError(f"{field_name} must contain at least {minimum} item(s).")
    return result


@dataclass
class Source:
    title: str
    url: str
    summary: str
    date: str = ""

    @classmethod
    def from_dict(cls, data: Any) -> "Source":
        if not isinstance(data, dict):
            raise ContractError("Each source must be an object.")
        title = _text(data.get("title"), "source.title")
        url = _text(data.get("url"), "source.url")
        if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).netloc:
            raise ContractError("Source URLs must be valid HTTP or HTTPS URLs.")
        summary = _text(data.get("summary"), "source.summary")
        date = data.get("date", "")
        if not isinstance(date, str):
            raise ContractError("source.date must be a string.")
        return cls(title=title, url=url, summary=summary, date=date.strip())


@dataclass
class ResearchBrief:
    selected_angle: str
    rationale: str
    findings: list[str]
    sources: list[Source]
    primary_keywords: list[str]
    secondary_keywords: list[str]
    search_intent: str
    audience_questions: list[str]
    candidate_subtopics: list[str]

    @classmethod
    def from_dict(cls, data: Any) -> "ResearchBrief":
        if not isinstance(data, dict):
            raise ContractError("The research brief must be an object.")
        raw_sources = data.get("sources")
        if not isinstance(raw_sources, list):
            raise ContractError("research.sources must be a list.")
        sources = [Source.from_dict(item) for item in raw_sources]
        if not sources:
            raise ContractError("Research returned no verifiable source URLs.")
        candidate_subtopics = _string_list(
            data.get("candidate_subtopics"), "candidate_subtopics", minimum=3
        )
        if len(candidate_subtopics) > 5:
            raise ContractError("candidate_subtopics must contain no more than 5 items.")
        return cls(
            selected_angle=_text(data.get("selected_angle"), "selected_angle"),
            rationale=_text(data.get("rationale"), "rationale"),
            findings=_string_list(data.get("findings"), "findings", minimum=1),
            sources=sources,
            primary_keywords=_string_list(
                data.get("primary_keywords"), "primary_keywords", minimum=1
            ),
            secondary_keywords=_string_list(
                data.get("secondary_keywords"), "secondary_keywords"
            ),
            search_intent=_text(data.get("search_intent"), "search_intent"),
            audience_questions=_string_list(
                data.get("audience_questions"), "audience_questions"
            ),
            candidate_subtopics=candidate_subtopics,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SEOResult:
    article: str
    seo_title: str
    meta_description: str
    slug: str
    keywords: list[str]
    internal_link_suggestions: list[str] = field(default_factory=list)

    @classmethod
    def from_dict(cls, data: Any) -> "SEOResult":
        if not isinstance(data, dict):
            raise ContractError("SEO output must be an object.")
        return cls(
            article=_text(data.get("article"), "article"),
            seo_title=_text(data.get("seo_title"), "seo_title"),
            meta_description=_text(data.get("meta_description"), "meta_description"),
            slug=_text(data.get("slug"), "slug"),
            keywords=_string_list(data.get("keywords"), "keywords", minimum=1),
            internal_link_suggestions=_string_list(
                data.get("internal_link_suggestions", []),
                "internal_link_suggestions",
            ),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ReviewResult:
    decision: str
    feedback: list[str]
    article: str
    research_needed: bool = False

    @classmethod
    def from_dict(cls, data: Any) -> "ReviewResult":
        if not isinstance(data, dict):
            raise ContractError("Review output must be an object.")
        decision = _text(data.get("decision"), "decision").upper()
        if decision not in {"APPROVED", "NEEDS_REVISION"}:
            raise ContractError("decision must be APPROVED or NEEDS_REVISION.")
        research_needed = data.get("research_needed", False)
        if not isinstance(research_needed, bool):
            raise ContractError("research_needed must be a boolean.")
        feedback = _string_list(data.get("feedback"), "feedback")
        if decision == "NEEDS_REVISION" and not feedback:
            raise ContractError("A revision decision must include actionable feedback.")
        return cls(
            decision=decision,
            feedback=feedback,
            article=_text(data.get("article"), "article"),
            research_needed=research_needed,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

