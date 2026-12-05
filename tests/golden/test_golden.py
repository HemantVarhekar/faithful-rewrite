"""Golden tests: the documented before/after examples must behave as the docs say."""

import json
from pathlib import Path

import pytest
from aitoh.core.analyze import analyze
from aitoh.core.classify import classify_text
from aitoh.core.verify import compare

FIX = Path(__file__).resolve().parents[2] / "evals" / "fixtures" / "rewrites"
EXPECTED = json.loads((Path(__file__).parent / "expected.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("lang", sorted(EXPECTED["rewrites"]))
def test_rewrite_examples(lang):
    exp = EXPECTED["rewrites"][lang]
    before = (FIX / f"{lang}.before.txt").read_text(encoding="utf-8")
    after = (FIX / f"{lang}.after.txt").read_text(encoding="utf-8")
    sb, sa = analyze(before).segments[0], analyze(after).segments[0]
    assert sb.language.code == exp["detected"]
    assert sb.decision == "rewrite" and sa.decision == "keep"
    assert sa.score < sb.score
    assert compare(before, after, lang=sb.language.code).verdict in exp["verdict_in"]


def test_classification_examples():
    assert classify_text("def f(x):\n    \"\"\"Doc.\n    More doc.\n    \"\"\"\n    return x\n") == "code"
    assert classify_text("## Plan\n- Phase 1: discovery\n- Phase 2: build\n- Milestone: launch\n") == "plan"
    assert classify_text("Just a normal paragraph about my weekend.") == "prose"
