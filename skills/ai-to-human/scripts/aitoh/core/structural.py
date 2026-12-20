"""Structural checks: rules that look at the shape of text rather than phrases.

Each check has the signature ``check(text, lang=..., script=..., **params)`` and yields
``(line, (col_start, col_end), matched_text)``. Document-level findings use line 1.
Parameters come from the rule's ``params`` in the JSON rule pack.
"""

from __future__ import annotations

import re
import statistics
from typing import Dict, Iterable, List, Tuple

from .scriptinfo import count_units, english_variant, split_sentences

Hit = Tuple[int, Tuple[int, int], str]


def _lines(text: str) -> List[str]:
    return text.split("\n")


def _prose_only(text: str) -> str:
    """Drop markdown code fences, headings and table rows so they don't distort prose statistics."""
    out, in_fence = [], False
    for ln in _lines(text):
        if ln.strip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or ln.lstrip().startswith(("#", "|")):
            continue
        out.append(re.sub(r"^\s*([-*•]|\d+[.)])\s+", "", ln))
    return "\n".join(out)


# --------------------------------------------------------------------------------------
# Prose
# --------------------------------------------------------------------------------------
def sentence_uniformity(text: str, lang: str, script: str, min_sentences: int = 6,
                        max_cv: float = 0.25) -> Iterable[Hit]:
    """All sentences about the same length (low coefficient of variation) [R§9 CSSN; R§4 dslop]."""
    sents = split_sentences(_prose_only(text), lang)
    lengths = [count_units(s, script) for s in sents if count_units(s, script) >= 3]
    if len(lengths) < min_sentences:
        return
    mean = statistics.mean(lengths)
    cv = statistics.pstdev(lengths) / mean if mean else 1.0
    if cv < max_cv:
        yield 1, (0, 0), f"{len(lengths)} sentences, length CV {cv:.2f} (very even rhythm)"


def connector_stacking(text: str, lang: str, script: str, connectors: Dict[str, List[str]] = None,
                       min_sentences: int = 5, min_ratio: float = 0.3) -> Iterable[Hit]:
    """Many sentences open with a stock connector (Moreover / 此外 / इसके अलावा …) [R§9 CSSN]."""
    words = (connectors or {}).get(lang) or (connectors or {}).get(lang.split("-")[0]) or []
    if not words:
        return
    sents = split_sentences(_prose_only(text), lang)
    if len(sents) < min_sentences:
        return
    low_words = [w.lower() for w in words]
    hits = [s for s in sents if any(s.lower().lstrip("\"'“«(").startswith(w) for w in low_words)]
    if len(hits) / len(sents) >= min_ratio:
        yield 1, (0, 0), f"{len(hits)}/{len(sents)} sentences open with a connector"


def em_dash_density(text: str, lang: str, script: str, max_per_100: float = 1.0,
                    min_count: int = 3) -> Iterable[Hit]:
    """Em-dash chains, unusual in most languages' everyday writing [R§9 Claude Code HQ; R§4 dslop]."""
    n = text.count("—")
    units = max(1, count_units(text, script))
    if n >= min_count and n * 100 / units > max_per_100:
        yield 1, (0, 0), f"{n} em-dashes in {units} words"


_TRIPLET = re.compile(
    r"\b[\w'’-]+(?: [\w'’-]+)?, [\w'’-]+(?: [\w'’-]+)?,? (?:and|or|y|e|et|ou|और|या|आणि|किंवा) [\w'’-]+",
    re.UNICODE)


def triplet_lists(text: str, lang: str, script: str, min_count: int = 3,
                  per_words: int = 250) -> Iterable[Hit]:
    """Lists that keep coming in threes ("fast, reliable, and scalable") (unsourced heuristic)."""
    body = _prose_only(text)
    n = len(_TRIPLET.findall(body))
    units = max(1, count_units(body, script))
    if n >= min_count and n / units * per_words >= min_count:
        yield 1, (0, 0), f"{n} three-item lists in {units} words"


_BOLD_LEAD = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+\*\*[^*\n]{1,60}\*\*\s*[:：—–-]")


def bold_lead_bullets(text: str, lang: str, script: str, min_count: int = 3) -> Iterable[Hit]:
    """Bullets that all start with a bold label and a colon [R§1 formatting signs]."""
    rows = [(i + 1, ln) for i, ln in enumerate(_lines(text)) if _BOLD_LEAD.match(ln)]
    if len(rows) >= min_count:
        line, ln = rows[0]
        yield line, (0, len(ln)), f"{len(rows)} bullets start with a **bold label**:"


_EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐✅❌]")


def emoji_bullets(text: str, lang: str, script: str, min_count: int = 2) -> Iterable[Hit]:
    """Headings or bullets decorated with emoji (✅ 🚀 💡) [R§1 formatting signs]."""
    rows = [(i + 1, ln) for i, ln in enumerate(_lines(text))
            if _EMOJI.search(ln[:6]) and ln.strip()]
    if len(rows) >= min_count:
        line, ln = rows[0]
        yield line, (0, len(ln)), f"{len(rows)} lines start with an emoji"


def spelling_consistency(text: str, lang: str, script: str, min_each: float = 1) -> Iterable[Hit]:
    """US and British spellings mixed in one document (unsourced heuristic; consistency check)."""
    _, us, gb = english_variant(text)
    if us >= min_each and gb >= min_each:
        yield 1, (0, 0), f"mixed spelling: {us:g} US vs {gb:g} UK markers"


def paragraph_uniformity(text: str, lang: str, script: str, min_paragraphs: int = 4) -> Iterable[Hit]:
    """Every paragraph has the same number of sentences (unsourced heuristic)."""
    paras = [p for p in re.split(r"\n\s*\n", _prose_only(text)) if p.strip()]
    if len(paras) < min_paragraphs:
        return
    counts = [len(split_sentences(p, lang)) for p in paras]
    if len(set(counts)) == 1 and counts[0] >= 2:
        yield 1, (0, 0), f"{len(paras)} paragraphs, each exactly {counts[0]} sentences"


# --------------------------------------------------------------------------------------
# Code
# --------------------------------------------------------------------------------------
_COMMENT = re.compile(r"^\s*(#|//|--|/\*|\*)\s?(.*)$")
_TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_STOP = {"the", "a", "an", "to", "of", "and", "or", "in", "on", "for", "with", "this", "that", "is", "it",
         "we", "from", "by", "as", "at", "be", "new", "variable", "value", "function"}


# What a narrating comment says when the code line only has an operator or keyword.
_OP_VERBS = [
    (re.compile(r"\+=|\+\+"), {"increment", "increase", "add"}),
    (re.compile(r"-=|--(?!\s)"), {"decrement", "decrease", "subtract"}),
    (re.compile(r"(?<![=!<>])=(?!=)"), {"set", "assign", "initialize", "initialise", "store", "create", "define"}),
    (re.compile(r"\bfor\b|\bwhile\b|\.forEach\b"), {"loop", "iterate", "go", "through"}),
    (re.compile(r"\bif\b"), {"check", "whether"}),
    (re.compile(r"\breturn\b"), {"return"}),
    (re.compile(r"\bprint(?:ln|f)?\b|console\.\w+\(|System\.(?:out|err)\.|\blog(ger)?\."),
     {"print", "log", "display", "output", "show"}),
    (re.compile(r"\.append\(|\.push\(|\.add\("), {"add", "append", "push"}),
    (re.compile(r"\bimport\b|\brequire\("), {"import", "load"}),
    (re.compile(r"\bopen\(|\.read\("), {"open", "read", "load"}),
]


def _split_ident(tok: str) -> List[str]:
    parts = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", tok).replace("_", " ").lower().split()
    return parts


def comment_restates_code(text: str, lang: str, script: str, min_overlap: float = 0.6,
                          min_words: int = 2) -> Iterable[Hit]:
    """A comment that just narrates the next line ("# increment counter" above counter += 1) [R§5]."""
    lines = _lines(text)
    for i, ln in enumerate(lines[:-1]):
        m = _COMMENT.match(ln)
        if not m:
            continue
        nxt = lines[i + 1]
        if not nxt.strip() or _COMMENT.match(nxt):
            continue
        cwords = [w.lower() for w in _TOKEN.findall(m.group(2)) if w.lower() not in _STOP]
        if len(cwords) < min_words:
            continue
        code_words = set()
        for tok in _TOKEN.findall(nxt):
            code_words.update(_split_ident(tok))
        for pattern, verbs in _OP_VERBS:
            if pattern.search(nxt):
                code_words.update(verbs)
        stems = lambda w: {w, w.rstrip("s"), w[:-2] if w.endswith("es") else w,  # noqa: E731
                           w[:-3] if w.endswith("ing") else w, w[:-1] if w.endswith("e") else w}
        hit = sum(1 for w in cwords if stems(w) & code_words)
        if hit / len(cwords) >= min_overlap:
            yield i + 1, (0, len(ln)), ln.strip()


def comment_ratio(text: str, lang: str, script: str, max_ratio: float = 0.5,
                  min_lines: int = 8) -> Iterable[Hit]:
    """Far more comment lines than a human would write [R§5 Whodunit, DEV]."""
    lines = [ln for ln in _lines(text) if ln.strip()]
    if len(lines) < min_lines:
        return
    # /* ... */ and /** ... */ blocks are API docs in Java, JavaScript, C and Go, the same job a Python docstring
    # does, and docstrings are not counted either. On 1,000 JDK methods and 1,000 npm functions, counting them
    # flagged 23% and 20% of human code; the narrating // comments are what this rule is for.
    in_block, kept = False, []
    for ln in lines:
        st = ln.strip()
        if in_block:
            in_block = "*/" not in st
            continue
        if st.startswith("/*"):
            in_block = "*/" not in st[2:]
            continue
        kept.append(ln)
    lines = kept
    comments = sum(1 for ln in lines if _COMMENT.match(ln))
    code = len(lines) - comments
    if code and comments / code > max_ratio:
        yield 1, (0, 0), f"{comments} comment lines for {code} code lines"


# --------------------------------------------------------------------------------------
# Plans
# --------------------------------------------------------------------------------------
_TASK = re.compile(r"^\s*(?:[-*•]|\d+[.)]|\[[ xX]\]|- \[[ xX]\])\s+\S")
_OWNER = re.compile(r"(owner|assignee|assigned to|responsible|accountable|lead:|dri\b|@\w+|"
                    r"responsable|encargado|propriétaire|responsável|जिम्मेदार|ज़िम्मेदार|जबाबदार|"
                    r"负责人|担当)", re.IGNORECASE)
_DATE = re.compile(r"(\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(/\d{2,4})?|\b(q[1-4]|h[12])\b|\bweek\s*\d+|"
                   r"\bsprint\s*\d+|\bday\s*\d+|\bby\s+(mon|tue|wed|thu|fri|jan|feb|mar|apr|may|jun|jul|aug|"
                   r"sep|oct|nov|dec)|deadline|due|semana\s*\d+|semaine\s*\d+|सप्ताह|आठवडा|"
                   r"\d+月\d+日|第\s*\d+\s*周|週目|\b(19|20)\d{2}\b)", re.IGNORECASE)
_DEPENDENCY = re.compile(r"(parallel|concurrent|in parallel|depends on|dependency|dependencies|blocked by|"
                         r"after\s+(step|task|phase)|prerequisite|meanwhile|at the same time|"
                         r"en paralelo|en parallèle|em paralelo|depende|समानांतर|एकाच वेळी|并行|並行|依存)",
                         re.IGNORECASE)
_PHASE_DUR = re.compile(r"(phase|stage|fase|étape|चरण|टप्पा|阶段|フェーズ)[^\n]{0,40}?\(?\s*(\d+)\s*"
                        r"(weeks?|days?|months?|semanas?|semaines?|jours?|dias?|días|सप्ताह|दिन|आठवडे|"
                        r"周|天|个月|週間|日間|か月)", re.IGNORECASE)
# The same phase written as a range: "Phase 1 (Weeks 1-4)", "Fase 2: semanas 5 a 8", "阶段一（第1-4周）".
_RANGE_SEP = r"\s*(?:-|–|—|~|to|a|à|até|से|ते|至|到|〜|～)\s*"
_PHASE_RANGE = re.compile(r"(phase|stage|fase|étape|चरण|टप्पा|阶段|フェーズ)[^\n]{0,40}?"
                          r"(?:(weeks?|days?|months?|sprints?|semanas?|semaines?|jours?|dias?|días|mois|meses|"
                          r"सप्ताह|दिन|आठवडे|आठवडा)\s*(\d+)" + _RANGE_SEP + r"(\d+)"
                          r"|第?\s*(\d+)" + _RANGE_SEP + r"(\d+)\s*(周|天|个月|週|日|か月))", re.IGNORECASE)


def _phase_durations(text: str) -> List[tuple]:
    durs: List[tuple] = []
    for line in _lines(text):
        m = _PHASE_RANGE.search(line)
        if m:  # a range wins: "第5-8周" is 4 weeks, not 8
            if m.group(2):
                unit, a, b = m.group(2).lower().rstrip("s"), int(m.group(3)), int(m.group(4))
            else:
                a, b, unit = int(m.group(5)), int(m.group(6)), m.group(7)
            if b >= a:
                durs.append((str(b - a + 1), unit))
            continue
        durs += [(d.group(2), d.group(3).lower().rstrip("s")) for d in _PHASE_DUR.finditer(line)]
    return durs


def _tasks(text: str) -> List[str]:
    return [ln for ln in _lines(text) if _TASK.match(ln)]


def plan_missing_owner(text: str, lang: str, script: str, min_tasks: int = 4) -> Iterable[Hit]:
    """A plan with tasks but nobody responsible for them (unsourced heuristic)."""
    if len(_tasks(text)) >= min_tasks and not _OWNER.search(text):
        yield 1, (0, 0), f"{len(_tasks(text))} tasks, no owners named"


def plan_missing_dates(text: str, lang: str, script: str, min_tasks: int = 4) -> Iterable[Hit]:
    """A plan with tasks but no dates, weeks or deadlines (unsourced heuristic)."""
    if len(_tasks(text)) >= min_tasks and not _DATE.search(text):
        yield 1, (0, 0), f"{len(_tasks(text))} tasks, no dates or deadlines"


def plan_sequential_only(text: str, lang: str, script: str, min_tasks: int = 6) -> Iterable[Hit]:
    """Everything listed in one sequence, nothing marked as parallel or dependent [R§7 Toptal]."""
    numbered = [ln for ln in _lines(text) if re.match(r"^\s*\d+[.)]\s", ln)]
    if len(numbered) >= min_tasks and not _DEPENDENCY.search(text):
        yield 1, (0, 0), f"{len(numbered)} numbered steps, no dependencies or parallel work stated"


def plan_uniform_phases(text: str, lang: str, script: str, min_phases: int = 3) -> Iterable[Hit]:
    """Every phase has the same duration (unsourced heuristic)."""
    durs = _phase_durations(text)
    if len(durs) >= min_phases and len(set(durs)) == 1:
        yield 1, (0, 0), f"{len(durs)} phases, all {durs[0][0]} {durs[0][1]}"


CHECKS = {
    "sentence_uniformity": sentence_uniformity,
    "connector_stacking": connector_stacking,
    "em_dash_density": em_dash_density,
    "triplet_lists": triplet_lists,
    "bold_lead_bullets": bold_lead_bullets,
    "emoji_bullets": emoji_bullets,
    "spelling_consistency": spelling_consistency,
    "paragraph_uniformity": paragraph_uniformity,
    "comment_restates_code": comment_restates_code,
    "comment_ratio": comment_ratio,
    "plan_missing_owner": plan_missing_owner,
    "plan_missing_dates": plan_missing_dates,
    "plan_sequential_only": plan_sequential_only,
    "plan_uniform_phases": plan_uniform_phases,
}
