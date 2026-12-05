"""Run the CI pipeline locally (same steps as .github/workflows/ci.yml).

    python tools/ci.py               # lint, registry, tests (all local Pythons), efficacy smoke + gates, bench
    python tools/ci.py --fast        # lint + tests on the current Python only

Exit code is non-zero if any step fails. A summary table is printed at the end.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pythons():
    """Every interpreter we can find for the CI matrix (3.9 minimum + current)."""
    found = [sys.executable]
    if sys.platform == "win32" and shutil.which("py"):
        for v in ("3.9", "3.13"):
            r = subprocess.run(["py", f"-{v}", "-c", "import sys;print(sys.executable)"], capture_output=True, text=True)
            if r.returncode == 0 and r.stdout.strip() not in found:
                found.append(r.stdout.strip())
    else:
        for name in ("python3.9", "python3.13"):
            p = shutil.which(name)
            if p and p not in found:
                found.append(p)
    return found


def step(name, cmd, results, env=None):
    t0 = time.time()
    print(f"\n=== {name}: {' '.join(map(str, cmd))}", flush=True)
    r = subprocess.run(cmd, cwd=ROOT, env=env)
    results.append((name, r.returncode == 0, round(time.time() - t0, 1)))
    return r.returncode == 0


def main() -> int:
    fast = "--fast" in sys.argv
    import os

    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    results = []
    step("lint (ruff)", [sys.executable, "-m", "ruff", "check", "skills", "tools", "tests"], results, env)
    step("registry in sync", [sys.executable, "tools/build_registry.py", "--check"], results, env)
    for py in ([sys.executable] if fast else pythons()):
        ver = subprocess.run([py, "-c", "import platform;print(platform.python_version())"], capture_output=True,
                             text=True).stdout.strip()
        has_pytest = subprocess.run([py, "-c", "import pytest"], capture_output=True).returncode == 0
        if not has_pytest:
            subprocess.run([py, "-m", "pip", "install", "-q", "pytest"], cwd=ROOT)
        step(f"tests (python {ver})", [py, "-m", "pytest", "-q"], results, env)
    if not fast:
        step("efficacy smoke (n=1000)", [sys.executable, "tools/eval.py", "--n", "1000"], results, env)
        step("efficacy gates", [sys.executable, "tools/gate.py", "reports/efficacy-smoke.json"], results, env)
        step("benchmark", [sys.executable, "tools/bench.py"], results, env)
    print("\n=== CI summary")
    for name, ok, secs in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}  ({secs}s)")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
