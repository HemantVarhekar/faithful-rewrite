"""Meaning check, layer 1 (plan.md G5): compare protected facts of the original and the rewrite.

Verdicts: PASS (clean) · REVIEW (soft warnings only) · FAIL (a hard fact lost, changed or invented).
Layer 2 (claims) is done by Claude; layer 3 (semantic) is an optional adapter.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from .model import Verdict
from .protect import extract, lang_entry, multiset_diff, ordered_diff, ordered_numbers, strip_placeholders
from .scriptinfo import dominant_script, identify


def _issue(kind: str, problem: str, items: List[str], severity: str) -> Dict[str, Any]:
    return {"kind": kind, "problem": problem, "items": items, "severity": severity}


def compare(original: str, rewrite: str, lang: Optional[str] = None,
            semantic: Optional[Any] = None) -> Verdict:
    if not lang:
        lang = str(identify(original)["code"])
    script = dominant_script(original)[0]
    # Placeholders are exempt on BOTH sides: a [TODO: …] already in the original is not a fact either.
    original_clean, _ = strip_placeholders(original)
    rewrite_clean, n_placeholders = strip_placeholders(rewrite)
    a = extract(original_clean, lang, script)
    b = extract(rewrite_clean, lang, script)
    issues: List[Dict[str, Any]] = []

    # Hard facts: anything lost or invented is a FAIL. Numbers are diffed in order of appearance so a
    # "changed" pair matches old and new by position, not alphabetically.
    for kind in ("numbers", "dates", "urls", "emails", "code"):
        if kind == "numbers":
            lost, added = ordered_diff(ordered_numbers(original_clean, lang, script),
                                       ordered_numbers(rewrite_clean, lang, script))
        else:
            lost, added = multiset_diff(getattr(a, kind), getattr(b, kind))
        if lost and added:
            issues.append(_issue(kind, "changed", [f"{x} → {y}" for x, y in zip(lost, added)], "fail"))
            lost, added = lost[len(added):], added[len(lost):]
        if lost:
            issues.append(_issue(kind, "lost", lost, "fail"))
        if added:
            issues.append(_issue(kind, "added", added, "fail"))

    # Quoted text must survive verbatim; new quotes are worth a look.
    lost_q, added_q = multiset_diff(a.quotes, b.quotes)
    if lost_q:
        issues.append(_issue("quotes", "lost or altered", lost_q, "fail"))
    if added_q:
        issues.append(_issue("quotes", "added", added_q, "review"))

    # Entities: a name from the original missing anywhere in the rewrite = FAIL; new names = REVIEW.
    lost_e = [e for e in a.entities if not re.search(r"(?<!\w)" + re.escape(e) + r"(?!\w)", rewrite_clean)]
    low_orig = original.lower()
    added_e = [e for e in b.entities if e.lower() not in low_orig]
    if lost_e:
        issues.append(_issue("entities", "lost", lost_e, "fail"))
    if added_e:
        issues.append(_issue("entities", "added", added_e, "review"))

    # Negation (only where the language marks it with separate words).
    entry = lang_entry(lang)
    mode = entry.get("negation", "unknown")
    strength = entry.get("negation_strength", "none")
    neg_status = "not checked (negation is part of the verb in this language; see claim check)"
    if mode == "lexical" and entry.get("negation_words"):
        neg_status = "checked"
        if a.negations != b.negations:
            issues.append(_issue("negations", "count changed", [f"{a.negations} → {b.negations}"],
                                 "fail" if strength == "strong" else "review"))
    elif mode == "unknown":
        neg_status = "not checked (no negation data for this language yet; see claim check)"

    # Modal strength. A real swap (must → may: obligation down AND possibility/recommendation up, or the
    # reverse) is a FAIL. A modal that merely disappears or appears is REVIEW: the claim check (layer 2)
    # decides whether the obligation itself was dropped or only filler around it.
    ob = (a.modals.get("obligation", 0), b.modals.get("obligation", 0))
    soft_a = a.modals.get("possibility", 0) + a.modals.get("recommendation", 0)
    soft_b = b.modals.get("possibility", 0) + b.modals.get("recommendation", 0)
    if ob[1] < ob[0] and soft_b > soft_a:
        issues.append(_issue("modals", "obligation weakened (must → may/should)",
                             [f"obligation {ob[0]} → {ob[1]}, softer {soft_a} → {soft_b}"], "fail"))
    elif ob[1] > ob[0] and soft_b < soft_a:
        issues.append(_issue("modals", "obligation strengthened (may/should → must)",
                             [f"obligation {ob[0]} → {ob[1]}, softer {soft_a} → {soft_b}"], "fail"))
    else:
        for cls in sorted(set(a.modals) | set(b.modals)):
            x, y = a.modals.get(cls, 0), b.modals.get(cls, 0)
            if x != y:
                word = "fewer" if y < x else "more"
                issues.append(_issue("modals", f"{word} {cls} modals", [f"{x} → {y}"], "review"))

    layer3: Dict[str, Any] = {"status": "not-implemented", "hint": "semantic layer 3 is planned for v0.2"}
    if semantic is not None:
        layer3 = semantic.score(original, rewrite_clean, lang)
        if layer3.get("status") == "warn":
            issues.append(_issue("semantic", "possible drift", layer3.get("notes", []), "review"))

    if any(i["severity"] == "fail" for i in issues):
        verdict = "FAIL"
    elif issues:
        verdict = "REVIEW"
    else:
        verdict = "PASS"
    layer1 = {
        "status": "fail" if verdict == "FAIL" else ("review" if verdict == "REVIEW" else "pass"),
        "issues": issues,
        "checked": {"numbers": len(a.numbers), "dates": len(a.dates), "urls": len(a.urls),
                    "emails": len(a.emails), "code": len(a.code), "quotes": len(a.quotes),
                    "entities": len(a.entities), "negations": a.negations, "modals": a.modals},
        "negation_check": neg_status,
    }
    return Verdict(verdict=verdict, layer1=layer1, layer3=layer3, placeholders_exempt=n_placeholders,
                   language=lang)
