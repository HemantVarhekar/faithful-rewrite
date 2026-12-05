import importlib.util
from pathlib import Path

import pytest

HAS_MUPDF = importlib.util.find_spec("pymupdf") is not None
HAS_PW = importlib.util.find_spec("playwright") is not None
FIX = Path(__file__).resolve().parents[2] / "evals" / "fixtures" / "rewrites"

pytestmark = pytest.mark.skipif(not HAS_MUPDF, reason="needs the [files] extra (pymupdf)")


def test_markdown_to_html_subset():
    from aitoh.adapters.pdf import markdown_to_html

    h = markdown_to_html("# T\n\nPara **b** `c` <x>\n\n- a\n- b\n\n1. one\n\n| A | B |\n|---|---|\n| 1 | 2 |\n")
    assert "<h1>T</h1>" in h and "<strong>b</strong>" in h and "<code>c</code>" in h and "&lt;x&gt;" in h
    assert "<ul>" in h and "<ol>" in h and "<table>" in h


def test_normalize_collapses_chromium_duplicate_matras():
    from aitoh.adapters.pdf import normalize_for_compare

    assert normalize_for_compare("जल्दीी होता") == normalize_for_compare("जल्दी होता")
    assert normalize_for_compare("| A |\n|---|\n| 1 |") == normalize_for_compare("A\n1")


@pytest.mark.skipif(not HAS_PW, reason="needs playwright + chromium")
@pytest.mark.parametrize("lang", ["en", "hi", "mr", "zh", "ja", "es", "fr", "pt"])
def test_build_and_verify_roundtrip(tmp_path, lang):
    from aitoh.adapters.pdf import build

    md = f"# Test\n\n{(FIX / f'{lang}.after.txt').read_text(encoding='utf-8')}\n\n- 42\n"
    res = build(md, str(tmp_path / "out.pdf"))
    if res["status"] == "error":
        pytest.skip(f"no PDF engine: {res['notes']}")
    assert res["status"] == "pass", res
    assert res["verify"]["text_similarity"] >= 0.99


@pytest.mark.skipif(not HAS_PW, reason="needs playwright + chromium")
def test_verify_catches_changed_number(tmp_path):
    from aitoh.adapters.pdf import build, verify_pdf

    res = build("Budget is 2500 dollars.", str(tmp_path / "a.pdf"), lang="en")
    if res["status"] == "error":
        pytest.skip("no PDF engine")
    v = verify_pdf(res["path"], "Budget is 3500 dollars.", "en")
    assert v["status"] == "fail" and v["numbers_lost"] == ["3500"]
