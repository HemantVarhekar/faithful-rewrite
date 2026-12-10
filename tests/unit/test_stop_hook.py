import json
import subprocess
import sys
from pathlib import Path

from conftest import SCRIPTS

HOOK = SCRIPTS / "stop_hook.py"

AI = ("In today's fast-paced digital landscape, remote work has become more than just a trend. It's important to "
      "note that it offers a myriad of benefits. Furthermore, it fosters a culture of trust and accountability, "
      "empowering teams to seamlessly navigate challenges. By leveraging cutting-edge collaboration tools, "
      "organizations can unlock their full potential. Moreover, this paradigm shift is a testament to the evolving "
      "nature of work. In conclusion, remote work is not just a passing fad; it is a fundamental shift that will "
      "continue to shape how we work.")
PLAIN = ("I checked the three files you named. The parser fails on empty lines because it splits on a single newline "
         "and then reads the first field without checking it exists. I changed it to skip blank lines and added a test "
         "with a blank line in the middle of the file. All 42 tests pass now. The other two files were fine, so I left "
         "them alone. I can also make the error message name the line number if you want; that would have made this "
         "one easier to find.")


def run(payload, env=None):
    import os

    e = dict(os.environ, **(env or {}))
    r = subprocess.run([sys.executable, "-I", str(HOOK)], input=json.dumps(payload).encode(), capture_output=True,
                       timeout=60, env=e)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout) if r.stdout.strip() else None


def transcript(tmp_path: Path, reply: str) -> str:
    rows = [{"type": "user", "message": {"role": "user", "content": "old prompt"}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": AI}]}},
            {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "new prompt"}]}},
            {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {}}]}},
            {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t", "content": "ok"}]}},
            {"type": "assistant", "message": {"content": [{"type": "text", "text": reply}]}}]
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    return str(p)


def test_ai_reply_is_sent_back_once(tmp_path):
    out = run({"transcript_path": transcript(tmp_path, AI), "stop_hook_active": False})
    assert out["decision"] == "block" and "landscape" in out["reason"]


def test_only_the_current_turn_is_checked(tmp_path):
    # the AI-sounding text sits in an earlier turn; a tool result is not a new prompt
    assert run({"transcript_path": transcript(tmp_path, PLAIN), "stop_hook_active": False}) is None


def test_never_blocks_twice():
    assert run({"last_assistant_message": AI, "stop_hook_active": True}) is None


def test_fails_open_on_bad_input(tmp_path):
    r = subprocess.run([sys.executable, "-I", str(HOOK)], input=b"not json", capture_output=True, timeout=30)
    assert r.returncode == 0 and not r.stdout.strip()
    assert run({"transcript_path": str(tmp_path / "missing.jsonl")}) is None


def test_code_blocks_and_short_replies_are_ignored():
    code = "Fix:\n\n```python\n" + "\n".join(f"x{i} = leverage({i})  # delve" for i in range(40)) + "\n```\n"
    assert run({"last_assistant_message": code}) is None
    assert run({"last_assistant_message": "In conclusion, we delve into a seamless landscape."}) is None


def test_bullet_reply_is_not_judged_as_a_project_plan():
    reply = "\n".join(f"- Checked step {i} of the importer and it reads the file correctly now" for i in range(12))
    assert run({"last_assistant_message": reply}) is None


def test_off_and_report_modes():
    assert run({"last_assistant_message": AI}, env={"AITOH_STOP_HOOK": "off"}) is None
    out = run({"last_assistant_message": AI}, env={"AITOH_STOP_HOOK": "report"})
    assert "systemMessage" in out and "decision" not in out
