"""Scoring and the rewrite decision (plan.md §2 step 6).

score = severity-weighted findings per 100 units (words, or 250 characters for scripts without spaces).
Rewrite when score >= threshold OR any high-severity finding.
The threshold is calibrated on human-written text (tools/calibrate.py); the value used is stored in
data/thresholds.json, with a provisional default of 3.0.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Tuple

from .model import SEVERITY_WEIGHT, Finding
from .scriptinfo import NO_SPACE_SCRIPTS, count_units

THRESHOLDS = Path(__file__).resolve().parents[1] / "data" / "thresholds.json"
DEFAULT_THRESHOLD = 3.0


@lru_cache(maxsize=1)
def thresholds() -> Dict[str, float]:
    if THRESHOLDS.exists():
        return json.loads(THRESHOLDS.read_text(encoding="utf-8")).get("thresholds", {})
    return {}


def threshold_for(content_type: str, lang: str) -> float:
    t = thresholds()
    for key in (f"{content_type}:{lang}", f"{content_type}:{lang.split('-')[0]}", f"{content_type}:*", "*"):
        if key in t:
            return float(t[key])
    return DEFAULT_THRESHOLD


def score(findings: List[Finding], text: str, script: str) -> Tuple[float, int]:
    """Return (score, units). Units are words, or characters/2.5 for no-space scripts (~= words)."""
    units = count_units(text, script)
    if script in NO_SPACE_SCRIPTS:
        units = max(1, round(units / 2.5))
    units = max(units, 20)  # very short texts: avoid one hit producing a huge score
    weight = sum(SEVERITY_WEIGHT[f.severity] for f in findings)
    return round(weight * 100 / units, 2), units


def decide(findings: List[Finding], s: float, threshold: float) -> str:
    if any(f.severity == "high" for f in findings) or s >= threshold:
        return "rewrite"
    return "keep"
