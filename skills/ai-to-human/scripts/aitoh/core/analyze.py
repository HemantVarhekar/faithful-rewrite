"""The ``analyze`` pipeline: segment → identify language → rules → score → protect (one pass).

One call returns everything Claude needs to decide and rewrite (architecture.md §5, lever 2).
"""

from __future__ import annotations

from typing import List, Optional

from .classify import classify_text, segment
from .model import Language, Protected, Report, Segment
from .protect import extract, lang_entry
from .rules import run_rules
from .score import decide, score, threshold_for
from .scriptinfo import dominant_script, identify

LOW_CONFIDENCE = 0.6


def _language(text: str, forced: Optional[str]) -> Language:
    info = identify(text)
    code = forced or str(info["code"])
    script = str(info["script"])
    if forced:
        conf = 1.0
    else:
        conf = float(info["confidence"])  # type: ignore[arg-type]
    base = code.split("-")[0]
    tier = (lang_entry(code) or lang_entry(base)).get("tier", "C")
    return Language(code=code, script=script, confidence=round(conf, 3), tier=tier,
                    romanized=bool(info["romanized"]), candidates=list(info["candidates"]))  # type: ignore[arg-type]


def analyze(text: str, ext: Optional[str] = None, lang: Optional[str] = None,
            content_type: Optional[str] = None) -> Report:
    if content_type:
        segs = [(content_type, 1, text.count("\n") + 1, text)]
    else:
        segs = segment(text, ext)
    prose_text = "\n".join(s[3] for s in segs if s[0] != "code") or text
    doc_lang = _language(prose_text, lang)
    warnings: List[str] = []
    if not lang and doc_lang.confidence < LOW_CONFIDENCE:
        warnings.append(
            f"language uncertain (best guess {doc_lang.code}, confidence {doc_lang.confidence}); "
            f"candidates: {', '.join(doc_lang.candidates) or 'none'}. Ask the user to confirm.")
    out: List[Segment] = []
    for i, (kind, start, end, body) in enumerate(segs, start=1):
        seg_lang = doc_lang
        rule_lang = doc_lang.code if doc_lang.code != "und" else "und"
        if doc_lang.romanized:
            rule_lang = doc_lang.code  # e.g. hi-Latn: only generic and code rules apply
        script = doc_lang.script if kind != "code" else (dominant_script(body)[0] or "Latn")
        findings, errored = run_rules(body, kind, rule_lang, script)
        for f in findings:
            f.line += start - 1
        for rid in errored:
            warnings.append(f"rule {rid} errored and was skipped")
        s, units = score(findings, body, script)
        thr = threshold_for(kind, rule_lang)
        if kind == "code":
            protected = Protected()
            neg = "none"
        else:
            protected = extract(body, rule_lang, script)
            entry = lang_entry(rule_lang)
            neg = entry.get("negation", "unknown") if entry.get("negation_words") else (
                "morphological" if entry.get("negation") == "morphological" else "unknown")
        out.append(Segment(
            id=f"s{i}", type=kind, span=[start, end], language=seg_lang, score=s, threshold=thr,
            decision=decide(findings, s, thr), findings=findings, protected=protected,
            negation_check=neg,
            stats={"units": units, "findings": len(findings),
                   "flag_only_rules": sorted({f.rule for f in findings if f.rule.startswith("code.") and
                                              f.rule in ("code.swallowed-exception", "code.generic-names")})},
        ))
    return Report(segments=out, warnings=warnings)


__all__ = ["analyze", "classify_text"]
