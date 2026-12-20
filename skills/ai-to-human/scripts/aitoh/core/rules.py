"""Rule engine: rules are data (architecture.md §4.1).

Three kinds of rule:
  lexicon    - phrase lists matched in one pass with Aho-Corasick (time independent of list size)
  regex      - precompiled regular expressions
  structural - named functions in core.structural, parameters taken from the rule

Every rule carries a ``source`` (a reference.md section or "unsourced-heuristic").
A failing rule is isolated: it is reported as errored and the others still run.
"""

from __future__ import annotations

import json
import re
from collections import deque
from dataclasses import dataclass, field
from functools import cache, lru_cache
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from .model import Finding
from .scriptinfo import NO_SPACE_SCRIPTS

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RULES_DIR = DATA_DIR / "rules"
VALID_KINDS = {"lexicon", "regex", "structural"}
VALID_SEVERITY = {"low", "medium", "high"}
VALID_TYPES = {"prose", "code", "plan", "slides"}


# --------------------------------------------------------------------------------------
# Aho-Corasick automaton (pure Python)
# --------------------------------------------------------------------------------------
class AhoCorasick:
    """Multi-pattern matcher. ``find`` yields (start, end, pattern_index) for every occurrence."""

    def __init__(self, patterns: Iterable[str]):
        self.patterns: List[str] = list(patterns)
        self.goto: List[Dict[str, int]] = [{}]
        self.fail: List[int] = [0]
        self.out: List[List[int]] = [[]]
        for idx, pat in enumerate(self.patterns):
            node = 0
            for ch in pat:
                nxt = self.goto[node].get(ch)
                if nxt is None:
                    nxt = len(self.goto)
                    self.goto[node][ch] = nxt
                    self.goto.append({})
                    self.fail.append(0)
                    self.out.append([])
                node = nxt
            self.out[node].append(idx)
        queue: deque = deque()
        for nxt in self.goto[0].values():
            queue.append(nxt)
        while queue:
            node = queue.popleft()
            for ch, nxt in self.goto[node].items():
                queue.append(nxt)
                f = self.fail[node]
                while f and ch not in self.goto[f]:
                    f = self.fail[f]
                cand = self.goto[f].get(ch, 0)
                self.fail[nxt] = cand if cand != nxt else 0
                self.out[nxt] = self.out[nxt] + self.out[self.fail[nxt]]

    def find(self, text: str):
        node = 0
        goto, fail, out, pats = self.goto, self.fail, self.out, self.patterns
        for i, ch in enumerate(text):
            while node and ch not in goto[node]:
                node = fail[node]
            node = goto[node].get(ch, 0)
            if out[node]:
                for idx in out[node]:
                    yield i - len(pats[idx]) + 1, i + 1, idx


# --------------------------------------------------------------------------------------
# Rule model and loading
# --------------------------------------------------------------------------------------
@dataclass
class Rule:
    id: str
    kind: str
    applies_to: List[str]
    languages: List[str]
    severity: str
    fix_hint: str
    source: str
    patterns: List[str] = field(default_factory=list)
    params: Dict[str, object] = field(default_factory=dict)
    since: str = "0.1.0"
    flag_only: bool = False

    def matches_language(self, lang: str) -> bool:
        if "*" in self.languages:
            return True
        base = lang.split("-")[0]
        return lang in self.languages or base in self.languages


def validate_rule(raw: dict) -> List[str]:
    """Return a list of problems with one raw rule dict (empty list = valid)."""
    errs = []
    for key in ("id", "kind", "applies_to", "languages", "severity", "fix_hint", "source"):
        if key not in raw:
            errs.append(f"missing '{key}'")
    if raw.get("kind") not in VALID_KINDS:
        errs.append(f"bad kind {raw.get('kind')!r}")
    if raw.get("severity") not in VALID_SEVERITY:
        errs.append(f"bad severity {raw.get('severity')!r}")
    if not set(raw.get("applies_to", [])) <= VALID_TYPES:
        errs.append(f"bad applies_to {raw.get('applies_to')!r}")
    if raw.get("kind") in ("lexicon", "regex") and not raw.get("patterns"):
        errs.append("lexicon/regex rule without patterns")
    if raw.get("kind") == "structural" and not raw.get("params", {}).get("check"):
        errs.append("structural rule without params.check")
    if not str(raw.get("source", "")).strip():
        errs.append("empty source")
    if raw.get("kind") == "regex":
        for p in raw.get("patterns", []):
            try:
                re.compile(p)
            except re.error as e:  # pragma: no cover - reported, not raised
                errs.append(f"bad regex {p!r}: {e}")
    return [f"{raw.get('id', '?')}: {e}" for e in errs]


@cache
def load_rules(rules_dir: str = str(RULES_DIR)) -> Tuple[Rule, ...]:
    rules: List[Rule] = []
    seen = set()
    for path in sorted(Path(rules_dir).glob("*.json")):
        pack = json.loads(path.read_text(encoding="utf-8"))
        for raw in pack.get("rules", []):
            problems = validate_rule(raw)
            if problems:
                raise ValueError(f"{path.name}: " + "; ".join(problems))
            if raw["id"] in seen:
                raise ValueError(f"{path.name}: duplicate rule id {raw['id']}")
            seen.add(raw["id"])
            rules.append(Rule(**{k: raw[k] for k in raw if k in Rule.__dataclass_fields__}))
    return tuple(rules)


# --------------------------------------------------------------------------------------
# Matching
# --------------------------------------------------------------------------------------
def _line_col(line_starts: List[int], pos: int) -> Tuple[int, int]:
    import bisect

    i = bisect.bisect_right(line_starts, pos) - 1
    return i + 1, pos - line_starts[i]


def _is_word_char(ch: str) -> bool:
    return ch.isalnum() or ch in "_'’" or (ch and 0x0900 <= ord(ch) <= 0x0DFF)


@lru_cache(maxsize=256)
def _automaton(patterns: Tuple[str, ...]) -> AhoCorasick:
    return AhoCorasick(patterns)


@lru_cache(maxsize=512)
def _compiled(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE | re.MULTILINE)


def run_rules(text: str, content_type: str, lang: str, script: str,
              rules: Optional[Iterable[Rule]] = None,
              structural: Optional[Dict[str, Callable]] = None) -> Tuple[List[Finding], List[str]]:
    """Apply every rule for this content type and language. Returns (findings, errored_rule_ids)."""
    from . import structural as structural_mod

    rules = load_rules() if rules is None else rules
    checks = structural if structural is not None else structural_mod.CHECKS
    low = text.lower()
    # str.lower() can change length ("İ" -> "i̇", two code points). Lexicon matching runs on `low`, so map
    # each position in `low` back to the original text before reporting columns or the matched text.
    if len(low) == len(text):
        to_orig: List[int] = list(range(len(text) + 1))
    else:
        to_orig = []
        for i, ch in enumerate(text):
            to_orig.extend([i] * len(ch.lower()))
        to_orig.append(len(text))
        low = "".join(ch.lower() for ch in text)
    line_starts = [0] + [m.end() for m in re.finditer("\n", text)]
    spaced = script not in NO_SPACE_SCRIPTS
    findings: List[Finding] = []
    errored: List[str] = []

    for rule in rules:
        if content_type not in rule.applies_to or not rule.matches_language(lang):
            continue
        try:
            if rule.kind == "lexicon":
                ac = _automaton(tuple(p.lower() for p in rule.patterns))
                for start, end, _idx in ac.find(low):
                    if spaced:
                        before = low[start - 1] if start > 0 else " "
                        after = low[end] if end < len(low) else " "
                        first, last = low[start], low[end - 1]
                        if (_is_word_char(first) and _is_word_char(before)) or (
                                _is_word_char(last) and _is_word_char(after)):
                            continue
                    excl = rule.params.get("exclude_contexts") if rule.params else None
                    if excl and any(low.find(x.lower(), max(0, start - len(x)), end + len(x)) != -1
                                    for x in excl):
                        continue
                    o_start, o_end = to_orig[start], to_orig[end - 1] + 1
                    line, col = _line_col(line_starts, o_start)
                    findings.append(Finding(rule.id, line, [col, col + (o_end - o_start)], rule.severity,
                                            text[o_start:o_end], rule.fix_hint, rule.source))
            elif rule.kind == "regex":
                for pat in rule.patterns:
                    for m in _compiled(pat).finditer(text):
                        if m.end() == m.start():
                            continue
                        line, col = _line_col(line_starts, m.start())
                        findings.append(Finding(rule.id, line, [col, col + (m.end() - m.start())],
                                                rule.severity, m.group(0)[:120], rule.fix_hint, rule.source))
            else:
                fn = checks[str(rule.params["check"])]
                for line, col_span, matched in fn(text, lang=lang, script=script, **{
                        k: v for k, v in rule.params.items() if k != "check"}):
                    findings.append(Finding(rule.id, line, list(col_span), rule.severity, matched[:120],
                                            rule.fix_hint, rule.source))
        except Exception:  # noqa: BLE001 - one broken rule must not break the run
            errored.append(rule.id)
    lexicon_ids = {r.id for r in rules if r.kind == "lexicon"}
    findings = _one_per_phrase(findings, lexicon_ids)
    findings.sort(key=lambda f: (f.line, f.col[0], f.rule))
    return findings, errored


def _one_per_phrase(findings: List[Finding], lexicon_ids: set) -> List[Finding]:
    """Word-list hits that overlap count once, keeping the strongest.

    Several lists can cover the same words: "it is important to note that" matched the filler-hedge rule and
    three overlapping mined phrases, so one phrase scored four times. Regex and structural findings are left
    as they are; their overlaps are separate problems (a "Step 1:" comment that also restates the code).
    """
    from .model import SEVERITY_WEIGHT

    lex = [f for f in findings if f.rule in lexicon_ids]
    rest = [f for f in findings if f.rule not in lexicon_ids]
    lex.sort(key=lambda f: (-SEVERITY_WEIGHT[f.severity], -(f.col[1] - f.col[0]), f.line, f.col[0], f.rule))
    kept: List[Finding] = []
    for f in lex:
        if not any(k.line == f.line and k.col[0] < f.col[1] and f.col[0] < k.col[1] for k in kept):
            kept.append(f)
    return rest + kept
