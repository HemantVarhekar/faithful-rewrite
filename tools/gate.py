"""Efficacy gates: fail CI when a metric drops below its floor.

    python tools/gate.py reports/efficacy-smoke.json

Floors are deliberately a little below the measured values (reports/efficacy.md) so that noise in
smaller CI samples doesn't flap, but a real regression fails the build.
"""

from __future__ import annotations

import json
import sys

FLOORS = {
    ("script_detection", "accuracy"): 0.99,
    ("digit_normalisation", "accuracy"): 1.00,
    ("cjk_numerals", "accuracy"): 1.00,
    ("sentence_splitting", "accuracy"): 0.97,
    ("language_id", "accuracy"): 0.95,
    ("en_us_vs_gb", "accuracy"): 0.95,
    ("content_classification", "accuracy"): 0.95,
    ("meaning_check", "trap_detection"): 0.96,
    ("meaning_check", "trap_surfaced"): 0.99,
    ("meaning_check", "faithful_not_failed"): 0.97,
    ("prose_hc3_en", "ai_flagged_tpr"): 0.55,
    ("prose_hc3_en", "auc"): 0.78,
    ("code_generated_vs_stdlib", "ai_flagged_tpr"): 0.95,
    ("plans_generated", "ai_flagged_tpr"): 0.95,
}
CEILINGS = {
    ("prose_hc3_en", "human_flagged_fpr"): 0.12,
    ("code_generated_vs_stdlib", "human_flagged_fpr"): 0.12,
    ("plans_generated", "human_flagged_fpr"): 0.12,
}


def main(path: str) -> int:
    data = json.load(open(path, encoding="utf-8"))
    by = {r["category"]: r for r in data["results"]}
    failed, checked = [], 0
    # A missing metric fails too: if a dataset download breaks in CI, its gates must not pass unchecked.
    for (cat, key), floor in FLOORS.items():
        checked += 1
        if cat not in by or key not in by[cat]:
            failed.append(f"{cat}.{key} missing from {path}")
        elif not by[cat][key] >= floor:
            failed.append(f"{cat}.{key} = {by[cat][key]:.3f} < {floor}")
    for (cat, key), ceil in CEILINGS.items():
        checked += 1
        if cat not in by or key not in by[cat]:
            failed.append(f"{cat}.{key} missing from {path}")
        elif not by[cat][key] <= ceil:
            failed.append(f"{cat}.{key} = {by[cat][key]:.3f} > {ceil}")
    for f in failed:
        print("GATE FAILED:", f)
    print(f"{checked} gates checked, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "reports/efficacy-smoke.json"))
