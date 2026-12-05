"""Data model shared by the core pipeline. Plain dataclasses, JSON-serialisable via ``to_dict``."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

SEVERITY_WEIGHT = {"low": 1, "medium": 2, "high": 3}


@dataclass
class Language:
    code: str  # e.g. "hi", "en-US", "und"
    script: str  # ISO 15924-ish, e.g. "Deva", "Latn", "Hani"
    confidence: float
    tier: str  # "A" | "B" | "C"
    romanized: bool = False
    candidates: List[str] = field(default_factory=list)


@dataclass
class Finding:
    rule: str
    line: int
    col: List[int]
    severity: str
    match: str
    fix_hint: str
    source: str


@dataclass
class Protected:
    numbers: List[str] = field(default_factory=list)
    dates: List[str] = field(default_factory=list)
    urls: List[str] = field(default_factory=list)
    emails: List[str] = field(default_factory=list)
    quotes: List[str] = field(default_factory=list)
    code: List[str] = field(default_factory=list)
    entities: List[str] = field(default_factory=list)
    negations: int = 0
    modals: Dict[str, int] = field(default_factory=dict)


@dataclass
class Segment:
    id: str
    type: str  # prose | code | plan | slides
    span: List[int]  # 1-based inclusive line range
    language: Language
    score: float
    threshold: float
    decision: str  # "rewrite" | "keep"
    findings: List[Finding]
    protected: Protected
    negation_check: str  # "lexical" | "morphological" | "none"
    stats: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Report:
    segments: List[Segment]
    warnings: List[str] = field(default_factory=list)
    schema: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class Verdict:
    verdict: str  # PASS | REVIEW | FAIL
    layer1: Dict[str, Any]
    layer3: Dict[str, Any]
    placeholders_exempt: int = 0
    language: Optional[str] = None
    schema: int = 1

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
