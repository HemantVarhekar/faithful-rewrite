"""PDFs the skill builds must not carry the names of the tools that made them."""

import pytest

pymupdf = pytest.importorskip("pymupdf")


def test_strip_metadata_leaves_only_the_title(tmp_path):
    from aitoh.adapters.pdf import strip_metadata

    path = tmp_path / "x.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "Budget: 48,000")
    doc.set_metadata({"title": "Notes", "creator": "Chromium", "producer": "Skia/PDF m159", "author": "someone"})
    doc.save(str(path))
    doc.close()
    strip_metadata(str(path), "Notes")
    data = path.read_bytes()
    for name in (b"Chromium", b"Skia", b"MuPDF", b"someone"):
        assert name not in data
    out = pymupdf.open(str(path))
    assert out.metadata["title"] == "Notes"
    assert "48,000" in out[0].get_text()
