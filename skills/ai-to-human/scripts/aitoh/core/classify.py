"""Content-type classification and segmentation (Strategy selector, architecture.md §4).

Order of evidence: file extension, then markdown code fences, then line-level structure.
"""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

CODE_EXT = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".kt", ".go", ".rs", ".rb", ".php", ".cs", ".cpp",
            ".cc", ".c", ".h", ".hpp", ".swift", ".scala", ".sh", ".bash", ".ps1", ".sql", ".r", ".m", ".lua",
            ".dart", ".pl", ".yaml", ".yml", ".toml"}
SLIDES_EXT = {".pptx", ".key", ".odp"}

_CODE_LINE = re.compile(
    r"^\s*(def |class |import |from \S+ import|function |const |let |var |public |private |protected |"
    r"return\b|if\s*\(|if .*:$|for\s*\(|for .* in .*:$|while\s*[(:]|try\s*[:{]|except\b|catch\s*\(|"
    r"#include|package |using |fn |func |\}|\{$|@\w+|SELECT |INSERT |UPDATE |CREATE TABLE)"
    r"|[;{]\s*$|^\s*\w+(\.\w+)*\s*=\s*[^=]|\w+\(.*\)\s*;?\s*$", re.IGNORECASE)
_SIGNATURE = re.compile(
    r"^\s*(?:async\s+)?def\s+\w+\s*\(.*\)\s*(?:->.*)?:\s*$|^\s*class\s+\w+(?:\(.*\))?\s*:\s*$|"
    r"^\s*(?:export\s+)?(?:async\s+)?function\s+\w+\s*\(|"
    r"^\s*(?:(?:public|private|protected|static|final|abstract|synchronized|default)\s+)+(?:<[^>]+>\s+)?"
    r"[\w<>\[\],.?]+\s+\w+\s*\(|"
    r"^\s*fn\s+\w+\s*\(|^\s*func\s+\w+\s*\(|^#include\s*<", re.MULTILINE)
_PLAN_WORDS = re.compile(
    r"\b(phase|milestone|timeline|roadmap|sprint|deliverable|owner|deadline|week \d|q[1-4]\b|kick-?off|"
    r"objective|okr|kpi|risk|dependency|backlog|rollout|go-live|launch plan|action items?|next steps|"
    r"fase|hito|cronograma|entregable|étape|jalon|calendrier|livrable|marco|entregável|प्रोजेक्ट|"
    r"समयरेखा|लक्ष्य|चरण|टप्पा|कालमर्यादा|阶段|里程碑|时间表|计划|フェーズ|マイルストーン|スケジュール|計画)",
    re.IGNORECASE)
_LIST_LINE = re.compile(r"^\s*(?:[-*•]|\d+[.)]|\[[ xX]\]|- \[[ xX]\])\s+\S")
_SLIDE_MARK = re.compile(r"^\s*(?:slide\s*\d+|---\s*$|#{1,2} slide)", re.IGNORECASE)


_HEADING = re.compile(r"^\s*#{1,3}\s+\S")
_TASK_MARK = re.compile(r"\[[ xX]\]|@\w|\bdue\b|\bowner\b|\d{4}-\d{2}-\d{2}", re.IGNORECASE)


def _deck_shape(lines: List[str], list_lines: int) -> bool:
    """A slide outline without "Slide N" markers: 3+ headings, each over a few short bullets, almost no running
    text, and headings that are mostly not plan words (a plan's headings say Phase, Risks, Milestones...)."""
    heads = [i for i, ln in enumerate(lines) if _HEADING.match(ln)]
    if len(heads) < 3 or list_lines < len(heads) - 1:
        return False
    other = len(lines) - len(heads) - list_lines
    if other > max(1, len(lines) // 5):
        return False
    sections = heads[1:] if re.match(r"^\s*#\s", lines[heads[0]]) else heads  # a deck title doesn't vote
    if sum(1 for i in sections if _PLAN_WORDS.search(lines[i])) * 2 >= len(sections):
        return False
    if any(_TASK_MARK.search(ln) for ln in lines):
        return False
    bounds = heads + [len(lines)]
    per_section = [bounds[k + 1] - bounds[k] - 1 for k in range(len(heads))]
    bullets = [ln for ln in lines if _LIST_LINE.match(ln)]
    return max(per_section) <= 7 and sum(len(b) for b in bullets) / max(1, len(bullets)) <= 90


def _block_comment_lines(lines: List[str]) -> int:
    """Lines inside /* ... */ blocks. Only C-family code has them; without this, a Java method under a long Javadoc
    read as prose (36% of 1,000 JDK methods). Counted only from a real "/*" opener, so "* item" bullets stay prose."""
    n, inside = 0, False
    for ln in lines:
        st = ln.strip()
        if inside:
            n += 1
            inside = "*/" not in st
        elif st.startswith("/*"):
            n += 1
            inside = "*/" not in st[2:]
    return n


def classify_text(text: str, ext: Optional[str] = None) -> str:
    """Return prose | code | plan | slides for one block of text."""
    ext = (ext or "").lower()
    if ext in CODE_EXT:
        return "code"
    if ext in SLIDES_EXT:
        return "slides"
    lines = [ln for ln in text.split("\n") if ln.strip()]
    if not lines:
        return "prose"
    code_hits = sum(1 for ln in lines if _CODE_LINE.search(ln)) + _block_comment_lines(lines)
    if len(lines) >= 3 and code_hits / len(lines) >= 0.5:
        return "code"
    # Strong signature (def/class/function header) + a fair share of code lines: docstrings and
    # comments can make code look mostly like prose, but the signature settles it.
    if _SIGNATURE.search(text) and len(lines) >= 2 and code_hits / len(lines) >= 0.25:
        return "code"
    slide_marks = sum(1 for ln in lines if _SLIDE_MARK.match(ln))
    if slide_marks >= 2:
        return "slides"
    list_lines = sum(1 for ln in lines if _LIST_LINE.match(ln))
    if _deck_shape(lines, list_lines):
        return "slides"
    plan_words = len(_PLAN_WORDS.findall(text))
    if list_lines >= 3 and (plan_words >= 2 or list_lines / len(lines) >= 0.6 and plan_words >= 1):
        return "plan"
    return "prose"


def segment(text: str, ext: Optional[str] = None) -> List[Tuple[str, int, int, str]]:
    """Split a document into typed segments: (type, start_line, end_line, text), 1-based inclusive.

    Fenced code blocks become code segments; the remaining text is classified as one block per
    contiguous run. A file with a code extension is one code segment.
    """
    if (ext or "").lower() in CODE_EXT:
        n = text.count("\n") + 1
        return [("code", 1, n, text)]
    lines = text.split("\n")
    segs: List[Tuple[str, int, int, str]] = []
    buf: List[str] = []
    buf_start = 1
    in_fence = False
    fence_start = 0
    for i, ln in enumerate(lines, start=1):
        if ln.strip().startswith("```"):
            if not in_fence:
                if any(x.strip() for x in buf):
                    body = "\n".join(buf)
                    segs.append((classify_text(body, ext), buf_start, i - 1, body))
                buf, in_fence, fence_start = [], True, i
            else:
                body = "\n".join(buf)
                segs.append(("code", fence_start, i, body))
                buf, in_fence, buf_start = [], False, i + 1
            continue
        if not buf and not in_fence:
            buf_start = i
        buf.append(ln)
    if any(x.strip() for x in buf):
        body = "\n".join(buf)
        kind = "code" if in_fence else classify_text(body, ext)
        segs.append((kind, fence_start if in_fence else buf_start, len(lines), body))
    return segs or [("prose", 1, len(lines), text)]
