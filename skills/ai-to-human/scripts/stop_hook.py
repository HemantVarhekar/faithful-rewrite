"""Claude Code Stop hook: check Claude's final reply for AI-writing tells and ask for one revision.

Wire it in settings.json (user level = every project):

    "hooks": {"Stop": [{"hooks": [{"type": "command",
        "command": "python -I \"C:/Users/<you>/.claude/skills/ai-to-human/scripts/stop_hook.py\"",
        "timeout": 15}]}]}

What it does
  * Reads the hook input (stdin JSON). Takes the reply text from `last_assistant_message` when Claude Code
    sends it, otherwise from the transcript: every assistant text block since the user's last prompt.
  * Removes code blocks, inline code, tables and URLs, then runs the stdlib analyzer on the prose.
  * If the prose is long enough and scores over the threshold with at least two findings, it returns
    {"decision": "block", "reason": ...}: Claude sees the findings and rewrites that reply once.
  * It never blocks twice in a row: when Claude Code says a Stop hook is already active, it lets the stop through.

It fails open: any error, a missing transcript or a short reply means "allow". Set AITOH_STOP_HOOK=off to
turn it off for a session, or AITOH_STOP_HOOK=report to only show findings without asking for a revision.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import List, Optional

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

MIN_WORDS = 60          # short replies are too small to judge
MIN_FINDINGS = 2        # one stray phrase is not worth a rewrite
MAX_LISTED = 6
_FENCE = re.compile(r"```.*?```", re.S)
_INLINE = re.compile(r"`[^`\n]+`")
_TABLE = re.compile(r"^\s*\|.*\|\s*$", re.M)
_URL = re.compile(r"https?://\S+")


def _text_blocks(content) -> List[str]:
    if isinstance(content, str):
        return [content]
    out = []
    for block in content or []:
        if isinstance(block, dict) and block.get("type") == "text":
            out.append(block.get("text", ""))
    return out


def _is_user_prompt(entry: dict) -> bool:
    msg = entry.get("message") or {}
    content = msg.get("content")
    if isinstance(content, str):
        return True
    return any(isinstance(b, dict) and b.get("type") == "text" for b in content or [])


def reply_from_transcript(path: str) -> str:
    texts: List[str] = []
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            kind = entry.get("type")
            if kind == "user" and not entry.get("isMeta") and _is_user_prompt(entry):
                texts = []  # a new prompt starts a new turn
            elif kind == "assistant":
                texts += _text_blocks((entry.get("message") or {}).get("content"))
    return "\n\n".join(t for t in texts if t.strip())


def prose_only(text: str) -> str:
    text = _FENCE.sub("\n", text)
    text = _TABLE.sub("", text)
    text = _INLINE.sub("x", text)
    return _URL.sub("", text)


def check(text: str) -> Optional[dict]:
    """Return a summary when the prose should be revised, else None."""
    from aitoh.core.analyze import analyze

    prose = prose_only(text)
    if len(prose.split()) < MIN_WORDS and len(prose) < 4 * MIN_WORDS:  # CJK has few spaces
        return None
    segs = [s for s in analyze(prose).segments if s.type in ("prose", "plan", "slides")]
    # Plan-structure rules (no owners, no dates, equal phases...) judge project plans, not how a chat reply
    # is written; a reply with a few bullet points is not a plan. Count writing tells only.
    flagged = [s for s in segs if s.decision == "rewrite"
               and sum(1 for f in s.findings if not f.rule.startswith("plan.")) >= MIN_FINDINGS]
    findings = [f for s in flagged for f in s.findings if not f.rule.startswith("plan.")]
    if not flagged or len(findings) < MIN_FINDINGS:
        return None
    return {"score": max(s.score for s in flagged), "threshold": flagged[0].threshold,
            "language": flagged[0].language.code, "findings": findings}


def reason_text(res: dict) -> str:
    lines = [f"ai-to-human check: your last reply reads as machine-written "
             f"(score {res['score']:.1f}, limit {res['threshold']:.1f}, language {res['language']}). "
             "Rewrite that reply once so it reads like a careful person wrote it. Keep every fact, number, "
             "name, path, command and code block exactly as it was. Fix these:"]
    seen = set()
    for f in res["findings"]:
        key = (f.rule, f.match.lower())
        if key in seen:
            continue
        seen.add(key)
        hint = f" ({f.fix_hint})" if getattr(f, "fix_hint", "") else ""
        lines.append(f"- \"{f.match[:80]}\": {f.rule}{hint}")
        if len(seen) >= MAX_LISTED:
            break
    lines.append("Send the rewritten reply only, with no note about this check.")
    return "\n".join(lines)


def main() -> int:
    mode = os.environ.get("AITOH_STOP_HOOK", "on").lower()
    if mode == "off":
        return 0
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except ValueError:
        return 0
    if data.get("stop_hook_active"):
        return 0  # Claude is already revising because of a Stop hook: never loop
    try:
        text = data.get("last_assistant_message") or ""
        if not text and data.get("transcript_path"):
            text = reply_from_transcript(data["transcript_path"])
        if not text.strip():
            return 0
        res = check(text)
    except Exception:  # fail open: a broken check must never block Claude
        return 0
    if not res:
        return 0
    if mode == "report":
        print(json.dumps({"systemMessage": f"ai-to-human: reply scored {res['score']:.1f} "
                                           f"(limit {res['threshold']:.1f}), {len(res['findings'])} findings"}))
        return 0
    print(json.dumps({"decision": "block", "reason": reason_text(res)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
