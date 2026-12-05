import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "ai-to-human" / "scripts"
for p in (SCRIPTS, ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

RAW = ROOT / "data" / "raw"


def has_raw(*parts: str) -> bool:
    return (RAW.joinpath(*parts)).exists()
