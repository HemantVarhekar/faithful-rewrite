"""`aitoh doctor`: check the environment and print exact fix commands (plan.md §9).

Every check returns {name, ok, detail, fix}. Never raises; never installs anything itself.
"""

from __future__ import annotations

import importlib
import os
import platform
import shutil
import sys
from typing import Callable, Dict, List

Check = Dict[str, object]


def _check(name: str, fn: Callable[[], str], fix: str) -> Check:
    try:
        detail = fn()
        return {"name": name, "ok": True, "detail": detail, "fix": ""}
    except Exception as e:  # noqa: BLE001 - doctor must never crash
        return {"name": name, "ok": False, "detail": f"{type(e).__name__}: {e}", "fix": fix}


def _pip(pkg: str) -> str:
    return f"{sys.executable} -m pip install {pkg}"


def _python() -> str:
    if sys.version_info < (3, 9):  # noqa: UP036 - doctor runs on whatever Python the user has
        raise RuntimeError(f"Python {platform.python_version()} < 3.9")
    return platform.python_version()


def _ram() -> str:
    total = None
    if sys.platform == "win32":
        import ctypes

        class MEMSTAT(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]

        st = MEMSTAT()
        st.dwLength = ctypes.sizeof(MEMSTAT)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        total = st.ullTotalPhys
    elif hasattr(os, "sysconf") and "SC_PHYS_PAGES" in os.sysconf_names:
        total = os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE")
    if total is None:
        return "unknown"
    return f"{total / 2**30:.1f} GB"


def _disk() -> str:
    free = shutil.disk_usage(os.path.expanduser("~")).free
    return f"{free / 2**30:.1f} GB free"


def _module(name: str) -> Callable[[], str]:
    def fn() -> str:
        mod = importlib.import_module(name)
        return getattr(mod, "__version__", "installed")
    return fn


def run(files: bool = False, deep: bool = False, langs: List[str] = ()) -> Dict[str, object]:
    checks: List[Check] = [
        _check("python>=3.9", _python, "Install Python 3.9 or newer"),
        _check("ram", _ram, ""),
        _check("disk", _disk, ""),
    ]
    if files:
        # EasyOCR downloads per-language recognition models on first use (no system packages needed).
        checks += [
            _check("pymupdf", _module("pymupdf"), _pip("pymupdf")),
            _check("pillow", _module("PIL"), _pip("pillow")),
            _check("opencv", _module("cv2"), _pip("opencv-python-headless")),
            _check("easyocr (image text)", _module("easyocr"),
                   _pip("torch --index-url https://download.pytorch.org/whl/cpu") + " && " + _pip("easyocr")),
            _check("pdf-engine (playwright)", _module("playwright"),
                   _pip("playwright") + " && python -m playwright install chromium"),
        ]
    if deep:
        checks += [
            _check("torch", _module("torch"),
                   _pip("torch --index-url https://download.pytorch.org/whl/cpu")),
            _check("sentence-transformers", _module("sentence_transformers"), _pip("sentence-transformers")),
            _check("transformers", _module("transformers"), _pip("transformers")),
        ]
    ok = all(c["ok"] for c in checks)
    return {"ok": ok, "platform": f"{platform.system()} {platform.release()}", "checks": checks}
