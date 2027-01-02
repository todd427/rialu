"""
v2_ideas/models.py — Domain vocabularies, exceptions, and strict validators
for RIALU-002 (Ideas, Investigation Notebooks, Contributions, Recall & Proposals).

Zero live network calls, zero schema modifications, stdlib + v2_records only.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlparse

from v2_records.ids import normalize_utc

# ── Vocabularies ─────────────────────────────────────────────────────────────

IDEA_STATES: frozenset[str] = frozenset({
    "captured",
    "incubating",
    "investigating",
    "deferred",
    "closed",
    "reopened",
})

IDEA_STATE_TRANSITIONS: dict[str, frozenset[str]] = {
    "captured": frozenset({"incubating", "investigating", "deferred", "closed"}),
    "incubating": frozenset({"investigating", "deferred", "closed"}),
    "investigating": frozenset({"incubating", "deferred", "closed"}),
    "deferred": frozenset({"incubating", "investigating", "reopened", "closed"}),
    "closed": frozenset({"reopened"}),
    "reopened": frozenset({"incubating", "investigating", "deferred", "closed"}),
}

INVESTIGATION_STATES: frozenset[str] = frozenset({
    "open",
    "active",
    "deferred",
    "closed",
    "reopened",
})

INVESTIGATION_STATE_TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"active", "deferred", "closed"}),
    "active": frozenset({"deferred", "closed"}),
    "deferred": frozenset({"open", "active", "reopened", "closed"}),
    "closed": frozenset({"reopened"}),
    "reopened": frozenset({"open", "active", "deferred", "closed"}),
}

PRIORITIES: frozenset[str] = frozenset({
    "low",
    "normal",
    "high",
    "urgent",
})

ACCESS_CLASSIFICATIONS: frozenset[str] = frozenset({
    "public_safe",
    "internal",
    "restricted",
})

CLASSIFICATION_RANK: dict[str, int] = {
    "public_safe": 0,
    "internal": 1,
    "restricted": 2,
}

NOTEBOOK_CORE_DOMAINS: tuple[str, ...] = (
    "question",
    "context",
    "prior_attempts",
    "literature_and_citations",
    "competition",
    "feasibility",
    "costs",
    "risks",
    "alternatives",
    "falsification_criteria",
    "smallest_informative_experiment",
)

NOTEBOOK_OPTIONAL_DOMAINS: tuple[str, ...] = (
    "commercial_assessment",
)

NOTEBOOK_DOMAINS: tuple[str, ...] = NOTEBOOK_CORE_DOMAINS + NOTEBOOK_OPTIONAL_DOMAINS
NOTEBOOK_DOMAIN_SET: frozenset[str] = frozenset(NOTEBOOK_DOMAINS)

EPISTEMIC_KINDS: frozenset[str] = frozenset({
    "missing_evidence",
    "hypothesis",
    "observation",
    "judgement",
    "owner_prose",
})

CONTRIBUTION_STANCES: frozenset[str] = frozenset({
    "neutral",
    "supports",
    "contradicts",
    "supersedes",
    "missing_source",
})

CITATION_AVAILABILITIES: frozenset[str] = frozenset({
    "available",
    "missing",
    "restricted_unavailable",
})

AUTHOR_KINDS: frozenset[str] = frozenset({
    "owner",
    "research_assistant",
    "external_reviewer",
    "synthetic_connector",
})

DECISION_CHOICES: tuple[str, ...] = (
    "create",
    "extend_existing",
    "investigate_further",
    "defer",
    "abandon",
)
DECISION_CHOICE_SET: frozenset[str] = frozenset(DECISION_CHOICES)

ALLOWED_LINK_SCHEMES: frozenset[str] = frozenset({
    "https",
    "http",
    "doi",
    "git",
    "mnemos",
    "local",
    "urn",
})

TAG_RE = re.compile(r"^[a-z0-9][a-z0-9._:-]{0,63}$")
SAFE_SOURCE_REF_RE = re.compile(r"^[^\s\x00-\x1f]{3,240}$")
MAX_SENTENCE_LEN = 2000
MAX_TITLE_LEN = 200
MAX_EXCERPT_LEN = 2000
MAX_BODY_LEN = 20000


# ── Typed Exceptions ─────────────────────────────────────────────────────────


class IdeasError(ValueError):
    """Base domain validation error for v2_ideas."""


class IdeasValidationError(IdeasError):
    """Raised on malformed input, invalid citation, or invalid vocabulary value."""


class IdeasStateTransitionError(IdeasError):
    """Raised on disallowed idea or investigation lifecycle transition."""


class ScopeAccessDeniedError(PermissionError):
    """Raised when a caller's synthetic AccessContext lacks permission."""


class NameOnlyMergeError(IdeasError):
    """Raised whenever an operation attempts to merge or equate records by name/title alone."""


class DecisionProposalPolicyError(PermissionError):
    """Raised when attempting privileged approval/revocation or prohibited side effects."""


# ── Validators & Normalisers ─────────────────────────────────────────────────


def require_non_empty_text(value: Any, *, field_name: str, max_len: int = MAX_BODY_LEN) -> str:
    """Validate that value is a non-empty bounded string."""
    if not isinstance(value, str):
        raise IdeasValidationError(f"{field_name} must be a string.")
    cleaned = value.strip()
    if not cleaned:
        raise IdeasValidationError(f"{field_name} must not be empty.")
    if len(cleaned) > max_len:
        raise IdeasValidationError(f"{field_name} exceeds maximum length of {max_len} characters.")
    return cleaned


def validate_optional_title(title: Optional[str]) -> Optional[str]:
    """Validate optional working title; blank/None returns None."""
    if title is None:
        return None
    if not isinstance(title, str):
        raise IdeasValidationError("title must be a string or None.")
    cleaned = title.strip()
    if not cleaned:
        return None
    if len(cleaned) > MAX_TITLE_LEN:
        raise IdeasValidationError(f"title exceeds maximum length of {MAX_TITLE_LEN} characters.")
    return cleaned


def derive_display_title(idea_sentence: str) -> str:
    """Derive a concise display fallback when the owner omits a working title."""
    compact = " ".join(idea_sentence.strip().split())
    if len(compact) <= 96:
        return compact
    return compact[:93].rstrip() + "..."


def validate_priority(priority: str) -> str:
    if not isinstance(priority, str) or priority.strip().lower() not in PRIORITIES:
        raise IdeasValidationError(
            f"Invalid priority {priority!r}; expected one of {sorted(PRIORITIES)}."
        )
    return priority.strip().lower()


def validate_classification(classification: str, *, field_name: str = "access_classification") -> str:
    if not isinstance(classification, str) or classification.strip().lower() not in ACCESS_CLASSIFICATIONS:
        raise IdeasValidationError(
            f"Invalid {field_name} {classification!r}; expected one of {sorted(ACCESS_CLASSIFICATIONS)}."
        )
    return classification.strip().lower()


def most_restrictive_classification(*classifications: str) -> str:
    """Return the strictest classification among the provided valid levels."""
    valid = [validate_classification(c) for c in classifications if c]
    if not valid:
        return "internal"
    return max(valid, key=lambda c: CLASSIFICATION_RANK[c])


def normalize_tags(tags: Optional[list[str]]) -> list[str]:
    """Normalize, validate, and deterministically deduplicate tags."""
    if tags is None:
        return []
    if not isinstance(tags, (list, tuple)):
        raise IdeasValidationError("tags must be a list of strings.")
    seen: set[str] = set()
    result: list[str] = []
    for raw in tags:
        if not isinstance(raw, str):
            raise IdeasValidationError(f"Each tag must be a string, got {type(raw).__name__}.")
        tag = raw.strip().lower()
        if not tag:
            continue
        if not TAG_RE.match(tag):
            raise IdeasValidationError(
                f"Invalid tag {raw!r}; must match lowercase slug/colon/dot pattern (1-64 chars)."
            )
        if tag not in seen:
            seen.add(tag)
            result.append(tag)
    return result


def normalize_links(links: Optional[list[dict[str, Any] | str]]) -> list[dict[str, str]]:
    """Validate optional provenance/reference links without performing any network access."""
    if links is None:
        return []
    if not isinstance(links, (list, tuple)):
        raise IdeasValidationError("links must be a list.")
    normalized: list[dict[str, str]] = []
    for item in links:
        if isinstance(item, str):
            ref = item.strip()
            label = ""
        elif isinstance(item, dict):
            ref = str(item.get("ref") or item.get("url") or "").strip()
            label = str(item.get("label") or "").strip()
        else:
            raise IdeasValidationError("Each link must be a string or dict with 'ref'/'url'.")
        if not ref:
            raise IdeasValidationError("Link reference must not be empty.")
        parsed = urlparse(ref)
        if parsed.scheme.lower() not in ALLOWED_LINK_SCHEMES:
            raise IdeasValidationError(
                f"Disallowed or missing link scheme in {ref!r}; allowed: {sorted(ALLOWED_LINK_SCHEMES)}."
            )
        if len(ref) > 512 or len(label) > 200:
            raise IdeasValidationError("Link reference or label exceeds maximum length.")
        normalized.append({"ref": ref, "label": label})
    return normalized


def validate_confidence(confidence: Optional[float]) -> Optional[float]:
    if confidence is None:
        return None
    if isinstance(confidence, bool) or not isinstance(confidence, (int, float)):
        raise IdeasValidationError("confidence must be a float in [0.0, 1.0] or None.")
    val = float(confidence)
    if val != val or val < 0.0 or val > 1.0:  # rejects NaN and out-of-range
        raise IdeasValidationError(f"confidence must be between 0.0 and 1.0, got {confidence!r}.")
    return val


@dataclass(frozen=True)
class CitationRecord:
    """Validated evidence citation with provenance, time, excerpt, and classification."""

    source_ref: str
    author_or_provider: str
    observed_at_utc: str
    access_classification: str
    permitted_excerpt: Optional[str] = None
    availability: str = "available"
    missing_reason: Optional[str] = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "source_ref": self.source_ref,
            "author_or_provider": self.author_or_provider,
            "observed_at_utc": self.observed_at_utc,
            "access_classification": self.access_classification,
            "permitted_excerpt": self.permitted_excerpt,
            "availability": self.availability,
            "missing_reason": self.missing_reason,
        }


def validate_citation(raw: dict[str, Any] | CitationRecord) -> dict[str, Any]:
    """Strictly validate a citation; refuses fabricated, empty, or malformed citations."""
    if isinstance(raw, CitationRecord):
        raw_dict = raw.to_dict()
    elif isinstance(raw, dict):
        raw_dict = dict(raw)
    else:
        raise IdeasValidationError("Citation must be a dict or CitationRecord.")

    if raw_dict.get("fabricated") is True:
        raise IdeasValidationError("Fabricated citations are strictly prohibited.")

    source_ref = require_non_empty_text(raw_dict.get("source_ref"), field_name="citation.source_ref", max_len=240)
    if not SAFE_SOURCE_REF_RE.match(source_ref):
        raise IdeasValidationError(
            f"citation.source_ref {source_ref!r} must be a non-whitespace stable reference (3-240 chars)."
        )
    if source_ref.lower().startswith(("todo", "tbd", "placeholder", "fake-auto", "invented")):
        raise IdeasValidationError(
            f"citation.source_ref {source_ref!r} appears to be a placeholder/fabricated reference."
        )

    author_or_provider = require_non_empty_text(
        raw_dict.get("author_or_provider"),
        field_name="citation.author_or_provider",
        max_len=160,
    )

    raw_ts = raw_dict.get("observed_at_utc")
    if raw_ts is None:
        raise IdeasValidationError("citation.observed_at_utc is required (never guessed).")
    try:
        obs_utc = normalize_utc(raw_ts)
    except ValueError as exc:
        raise IdeasValidationError(f"Malformed citation.observed_at_utc: {exc}") from exc
    if obs_utc is None:
        raise IdeasValidationError("citation.observed_at_utc is required.")

    classification = validate_classification(
        raw_dict.get("access_classification", "internal"),
        field_name="citation.access_classification",
    )

    availability = str(raw_dict.get("availability", "available")).strip().lower()
    if availability not in CITATION_AVAILABILITIES:
        raise IdeasValidationError(
            f"Invalid citation.availability {availability!r}; expected one of {sorted(CITATION_AVAILABILITIES)}."
        )

    raw_excerpt = raw_dict.get("permitted_excerpt")
    if availability == "available":
        permitted_excerpt = require_non_empty_text(
            raw_excerpt,
            field_name="citation.permitted_excerpt",
            max_len=MAX_EXCERPT_LEN,
        )
        missing_reason = None
    else:
        permitted_excerpt = (
            require_non_empty_text(raw_excerpt, field_name="citation.permitted_excerpt", max_len=MAX_EXCERPT_LEN)
            if raw_excerpt is not None and str(raw_excerpt).strip()
            else None
        )
        missing_reason = require_non_empty_text(
            raw_dict.get("missing_reason") or f"Source marked {availability}",
            field_name="citation.missing_reason",
            max_len=500,
        )

    return CitationRecord(
        source_ref=source_ref,
        author_or_provider=author_or_provider,
        observed_at_utc=obs_utc,
        access_classification=classification,
        permitted_excerpt=permitted_excerpt,
        availability=availability,
        missing_reason=missing_reason,
    ).to_dict()


def validate_citations(citations: Optional[list[dict[str, Any] | CitationRecord]]) -> list[dict[str, Any]]:
    if citations is None:
        return []
    if not isinstance(citations, (list, tuple)):
        raise IdeasValidationError("citations must be a list.")
    return [validate_citation(c) for c in citations]
