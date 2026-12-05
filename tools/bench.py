"""Resource benchmark for plan.md §9: wall time and peak memory of `aitoh analyze` and `verify`.

    python tools/bench.py            # prints JSON and writes reports/bench.json

Peak memory is the child process's peak working set / max RSS, measured from outside the process.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "skills/ai-to-human/scripts/aitoh.py"
FIX = ROOT / "evals/fixtures/rewrites"


def _peak_rss_windows(proc: subprocess.Popen) -> int:
    import ctypes
    from ctypes import wintypes

    class PMC(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    ctypes.windll.psapi.GetProcessMemoryInfo(int(proc._handle), ctypes.byref(pmc), pmc.cb)  # type: ignore[attr-defined]
    return pmc.PeakWorkingSetSize


def measure(args) -> dict:
    t0 = time.perf_counter()
    if sys.platform == "win32":
        proc = subprocess.Popen([sys.executable, "-I", str(CLI), *args], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
        proc.wait()
        peak = _peak_rss_windows(proc)
    else:
        import resource

        subprocess.run([sys.executable, "-I", str(CLI), *args], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=False)
        ru = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        peak = ru * (1 if sys.platform == "darwin" else 1024)
    return {"seconds": round(time.perf_counter() - t0, 3), "peak_mb": round(peak / 2**20, 1)}


def main() -> int:
    tmp = Path(tempfile.mkdtemp())
    pages = (FIX / "en.before.txt").read_text(encoding="utf-8")
    ten_pages = tmp / "ten_pages.txt"
    ten_pages.write_text(("\n\n".join([pages] * 60)), encoding="utf-8")  # ~ 10 pages of prose
    rows = {
        "analyze_short_en": measure(["analyze", "--in", str(FIX / "en.before.txt")]),
        "analyze_short_hi": measure(["analyze", "--in", str(FIX / "hi.before.txt")]),
        "analyze_10_pages": measure(["analyze", "--in", str(ten_pages)]),
        "verify_short": measure(["verify", "--original", str(FIX / "en.before.txt"), "--rewrite",
                                 str(FIX / "en.after.txt")]),
        "verify_10_pages": measure(["verify", "--original", str(ten_pages), "--rewrite", str(ten_pages)]),
    }
    if "--files" in sys.argv:
        img_fix = ROOT / "evals/fixtures/images"
        ocr_json = tmp / "ocr.json"
        rows["pdf_build_hi"] = measure(["pdf", "build", "--in", str(FIX / "hi.after.txt"), "--out", str(tmp / "hi.pdf")])
        rows["pdf_extract"] = measure(["pdf", "extract", "--in", str(tmp / "hi.pdf")])
        rows["image_extract_en (OCR, models cached)"] = measure(["image", "extract", "--in", str(img_fix / "en.png"),
                                                                  "--lang", "en", "--out", str(ocr_json)])
        rows["image_build_en (erase+draw+re-OCR)"] = measure(["image", "build", "--in", str(img_fix / "en.png"),
                                                               "--lang", "en", "--regions", str(ocr_json),
                                                               "--edits", str(img_fix / "en.edits.json"),
                                                               "--out", str(tmp / "en.png")])
    out = {"platform": f"{platform.system()} {platform.release()}", "python": platform.python_version(),
           "cpus": os.cpu_count(), "results": rows}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports/bench.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
