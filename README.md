# Faithful Rewrite

[![CI](https://github.com/HemantVarhekar/faithful-rewrite/actions/workflows/ci.yml/badge.svg)](https://github.com/HemantVarhekar/faithful-rewrite/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)
![No GPU needed](https://img.shields.io/badge/GPU-not%20needed-green.svg)

**A Claude skill that rewrites AI-sounding drafts so they read naturally, then checks that no number, date, name or "not" changed.**

It works on prose, code comments, project plans, PDFs and slide images, in English (US/UK), Hindi, Marathi, Spanish, French, Portuguese, Chinese and Japanese, plus basic support for 100+ more languages. It runs on an ordinary laptop. Inside the repo the skill and plugin are called `ai-to-human`.

```
Before  In today's fast-paced digital landscape, remote work has emerged as a transformative force…
        It is important to note that… Moreover… Furthermore… In conclusion, remote work is not just
        a trend; it is a fundamental shift… Our team of 12 people moved to remote work in March 2024.

After   Our team of 12 people moved to remote work in March 2024.
        Remote work gives people more control over their hours… The downsides are real…

        AI-tell score 10.6 → 0.0 · Meaning check: 12 people ✓  March 2024 ✓  no claims added or dropped
```

## Contents

[What it does](#what-it-does) · [How it works](#how-it-works) · [Install](#install) · [Usage](#usage) · [Languages](#languages) · [Results](#results) · [Limits](#limits) · [Roadmap](#roadmap) · [Development](#development) · [Credits](#credits)

## What it does

Good English prose humanizers already exist ([blader/humanizer](https://github.com/c-b-g-m/blader-humanizer), [stop-slop](https://github.com/hardikpandya/stop-slop)). This one covers what they leave out:

| | Existing skills | Faithful Rewrite |
|---|---|---|
| English prose | ✓ | ✓ |
| **Code** comments and docstrings in Python, Java and JavaScript (code behaviour never changes) | – | ✓ |
| **Plans** (asks for missing owners and dates, never invents them) | – | ✓ |
| **Other languages** (Hindi, Marathi, Chinese, Japanese…; 100+ at a basic level) | – | ✓ |
| **Meaning check**: numbers, dates, names, links, negations and must/may verified after every rewrite | – | ✓ |
| **PDF in → PDF out**, **image text replacement** with an OCR re-read | – | ✓ |

The aim is clearer writing with the facts intact. It is **not** a tool for getting past AI detectors, and it never claims to prove who wrote something: detectors are unreliable and biased against non-native writers ([reference.md §3](reference.md)).

## How it works

```mermaid
flowchart TD
    IN["Your draft: text, code, plan,<br/>PDF or slide image"] --> X{"File?"}
    X -- "PDF" --> PX["Extract the text layer"]
    X -- "Image" --> IX["OCR the lines,<br/>Claude corrects misreads"]
    X -- "Text or code" --> A
    PX --> A
    IX --> A
    A["<b>Analyze</b> (Python stdlib, ~0.4 s)<br/>content type · language · script<br/>AI-style patterns, each with a cited source<br/>facts that must not change"] --> D{"Score over the<br/>calibrated threshold?"}
    D -- "No" --> KEEP["Leave it alone and say so"]
    D -- "Yes" --> R["<b>Rewrite</b> (Claude)<br/>guides per content type and language<br/>missing facts become [TODO] or a question"]
    R --> M["<b>Meaning check</b><br/>layer 1, script: numbers in any digits, dates,<br/>names, links, quotes, negations, must/may<br/>layer 2, Claude: claims dropped, added or weakened"]
    M --> V{"Verdict"}
    V -- "FAIL" --> FIX["Fix the listed issues<br/>(at most 2 repair loops)"]
    FIX --> M
    V -- "PASS or REVIEW" --> OUT{"Output"}
    OUT -- "Text or code" --> REP["Report: rewrite, what changed,<br/>verdict, language tier"]
    OUT -- "PDF" --> PB["Rebuild the PDF, re-extract it<br/>and compare with the rewrite"]
    OUT -- "Image" --> IB["Redraw the text, OCR it again,<br/>check every number"]
    PB --> REP
    IB --> REP
```

1. One script call, with no third-party packages, finds the content type, the language and script, the AI-style patterns and a score, and lists the facts that must survive the rewrite.
2. If the text already reads human, the skill says so and changes nothing.
3. Otherwise Claude rewrites it, following the reference for that content type and language. It never invents a fact; anything missing becomes a `[TODO]` or a question for you.
4. The script compares the protected facts and Claude compares the claims. A `FAIL` sends the rewrite back for at most two repairs. If it still fails, you get the best version with the open issues listed.
5. A rebuilt PDF or image is read back and compared before it is handed over. A file that fails is saved as `*.FAILED.pdf` / `*.FAILED.png` and never passed off as done.

More detail: [architecture.md](architecture.md) (how), [plan.md](plan.md) (what and why), [reference.md](reference.md) (sources).

## Install

In Claude Code:

```
/plugin marketplace add HemantVarhekar/faithful-rewrite
/plugin install ai-to-human@ai-to-human
```

The core needs only Python 3.9+. PDFs and images need optional extras:

| Profile | Adds | Install |
|---|---|---|
| **Basic** | Prose, code, plans; meaning check | nothing |
| **Files** | PDF in/out, image text replacement | `pip install -r skills/ai-to-human/scripts/requirements-output.txt` then `python -m playwright install chromium` (CPU-only torch for OCR: see the file) |

`python skills/ai-to-human/scripts/aitoh.py doctor --files` shows what's missing and the command that fixes it.

## Usage

Ask in plain words:

- *"make this sound less like AI"*
- *"clean up the comments in ReportService.java"*
- *"humanize this plan"*
- *"rewrite this Hindi paragraph so it sounds natural"*
- *"rewrite the text on this slide"*

Sample files for every case, with the result to expect: [samples/TRY-IT.md](samples/TRY-IT.md).

### Always-on mode (optional, Claude Code only)

A skill runs when Claude decides your request needs it. To apply the rules to every reply, add two things:

1. **Writing rules** in your user-level `~/.claude/CLAUDE.md`. Copy [always-on-rules.md](skills/ai-to-human/references/always-on-rules.md) into it, and Claude writes that way from the first draft.
2. **A Stop hook** that checks each finished reply with the stdlib analyzer (about 0.4 s). If the prose shows two or more writing tells over the threshold, Claude gets the findings and rewrites that reply once. It never asks twice in a row. It skips code blocks, tables, replies under 60 words and plan-structure rules (a bulleted reply is not a project plan), and on any error it lets the reply through. Add to `~/.claude/settings.json`:

```json
"hooks": {
  "Stop": [{ "hooks": [{ "type": "command", "timeout": 20,
    "command": "python -I \"<home>/.claude/skills/ai-to-human/scripts/stop_hook.py\"" }] }]
}
```

Use the path where the skill is installed. `AITOH_STOP_HOOK=report` only shows the score; `AITOH_STOP_HOOK=off` turns it off. On the local sample set it sends back 59 % of real ChatGPT English answers and 78 % of Chinese ones, and 1.3 % / 3.7 % of human English / Chinese text. On 33 real Claude Code replies from one long working session it sent back none. Claude.ai chat has no hooks: paste the rules into your profile preferences instead.

## Languages

| Tier | Meaning | Languages |
|---|---|---|
| **A-draft** | Curated rules + examples, **not yet reviewed by native speakers** | English (US/UK), Hindi, Marathi, Spanish, French, Portuguese, Chinese, Japanese |
| **C** | Generic structural rules + full script, digit and sentence handling | 106 more, including all 22 scheduled Indian languages and the world top 100 |

Native speakers: reviews that promote a language to tier A are very welcome (open an issue).

## Results

Generated by `python tools/eval.py` ([reports/efficacy.md](reports/efficacy.md), ≥10,000 cases per category, thresholds calibrated on held-out human text) and `python tools/run_bulk_samples.py` ([reports/bulk-samples.md](reports/bulk-samples.md), 39 sets of 1,000).

**Meaning check and text handling**

| What | Cases | Result |
|---|---|---|
| Catches a changed fact (number, date, link, name, must→may, negation) | 7,000 traps, 8 languages | **98.2 % FAIL · 100 % surfaced** (FAIL or REVIEW) |
| …and doesn't fail a faithful rewrite | 3,000 | **100 % not failed** (95.8 % clean PASS) |
| Language ID (8 languages + US/UK English) | 10,000 + 10,000 | **98.3 %** · **99.5 %** |
| Sentence splitting, any script / digits in 31 scripts / CJK numerals | 10,000 each | **99.2 %** · **100 %** · **100 %** |
| Content type (prose / code / plan) | 10,000 | **98.3 %** |

**Spotting AI-style text in real model output**

| What | Cases | Result |
|---|---|---|
| Newer models' English (COLING 2025 dev split): GPT-4o / Llama-3-70B / Gemma-2-9B | 1,000 each | **71.0 % · 51.0 % · 53.0 %** flagged (were 49.0 · 41.2 · 38.4 % before the mined phrase list); human text from the same tasks 7.7 % wrongly flagged |
| ChatGPT English (HC3, early 2023, held-out) | 10,000 | **60.1 %** flagged at 6.5 % human false positives (AUC 0.81) |
| ChatGPT Chinese (HC3-Chinese, held-out) | 4,798 | **78.3 %** flagged at 11.9 % human false positives (AUC 0.89) |
| GPT-3 / GPT-3.5 Chinese (COLING 2025, Baike/Web QA) | 1,000 | **48.0 %** flagged; matching human text 4.5 % wrongly flagged |

**Leaving human work alone**

| What | Cases | Wrongly flagged |
|---|---|---|
| Wikipedia text, 8 languages | 2,700 | **0.6–3.4 %** |
| Code: Python stdlib / JDK 21 Java / hand-written npm JavaScript | 1,000 each | **4.0 % · 1.3 % · 4.3 %** |

**Checked by an outside detector** ([Fast-DetectGPT](reports/fast-detectgpt.md), English, run locally on CPU; threshold set so 5 % of human text is judged AI)

| What | Cases | Judged human |
|---|---|---|
| AI drafts (GPT-4o, Llama-3-70B, Gemma-2-9B), before the rewrite | 24 | **12.5 %** |
| The same drafts after the skill's rewrite and meaning check | 24 | **70.8 %** (score lower on all 24) |
| Human text from the same tasks | 120 | 95.8 % |

**Files and speed**

| What | Cases | Result |
|---|---|---|
| PDF rebuild: text re-extracted intact (8 languages) | 8 docs | **≥ 99.65 %** similarity, numbers 100 % |
| Image text replacement re-read by OCR (8 languages) | 1,000 slides | **100 %** pass the re-read check · **95.1 %** strict pass |
| Core speed / memory (10 pages) | | **0.35 s · 22 MB** |

How to read these:
- The detection rows answer "is a rewrite worth it?", not "who wrote this?".
- The COLING rows come closest to real-world accuracy: real output from 2024 models, scored on rows the phrase list was not mined from (`python tools/fetch_data.py coling coling-train`, then `python tools/mine_phrases.py en --coling`). About half of Llama-3 and Gemma-2 text still passes, partly because it was prompted to imitate a style (a child's voice, WikiHow's format).
- Template-built AI samples (code, plans, slides, and prose in the other languages) score 100 %. That shows the rules fire end to end; it is not evidence of real-world accuracy.
- The outside check is a second opinion, not the goal. On 24 rewrites it moved most of them into the human range, short of the 95 % aimed for, and the share depends on the threshold (41.7 % at a 10 % false-flag threshold). Claude wrote the rewrites, which is how the skill works, but Claude's own habits are part of the result. Details: [reports/fast-detectgpt.md](reports/fast-detectgpt.md).
- Nobody has yet asked people whether the rewrites read better. See [Roadmap](#roadmap).

To measure it on what today's AI tools write, use the prompt pack in [samples/real-ai/PROMPTS.md](samples/real-ai/PROMPTS.md): 20 everyday prompts in each of the 8 languages. Paste them into ChatGPT, Gemini or any other tool, save the answers under `data/real-ai/<tool>/<lang>/`, and run `python tools/score_real_ai.py`.

## Limits

- Code rules are tested on Python, Java and JavaScript (1,000 human and 1,000 AI-style samples each). Other languages are recognised by file extension and get the same comment rules, untested.
- Style patterns are evidence, not proof of authorship. Human writers trigger them too, especially in formal registers.
- Tier-A-draft languages are unreviewed, and the Hindi and Marathi AI-style test samples are built from templates. Japanese has no published source for AI tells yet.
- Outside AI detectors, including Fast-DetectGPT, are built mainly for English. Their scores for the other seven languages would be much less reliable, so only English is reported.
- The meaning check's layer 1 can't see negation built into verbs (Japanese, Tamil, Turkish…) or names at the start of a sentence; layer 2 (Claude's claim check) covers those.
- Image editing suits slides, screenshots and posters, not stylized, handwritten or photographed text. OCR misreads numbers, so Claude cross-checks them. The re-read check forgives known OCR mix-ups (O for 0; ₹ read as २, ३ or र; a thousands comma read as a space or a period) and re-reads number lines at 2× size. A number it still can't read back gives `check-numbers`, which means "look at the preview", not "wrong".
- New PDFs are clean re-layouts of the rewritten text, not pixel copies of the original design.
- Video and audio are out of scope.

## Roadmap

v0.2:
- A larger outside check: more rewrites, the paper's 2.7B scoring model on a GPU, and a second detector.
- Word (.docx) and PowerPoint (.pptx) in and out.
- Native-speaker review of the Hindi, Marathi and other tier-A-draft rules.
- A semantic layer 3 for the meaning check.
- Feedback from real users: was the rewrite better than the draft?

## Development

```
python tools/fetch_data.py        # public test data (Tatoeba, HC3, Wikipedia, COLING 2025, stdlib/JDK/npm code) into data/ (gitignored)
python -m pytest -q               # unit + golden tests (AITOH_SLOW=1 adds OCR end-to-end)
python tools/eval.py              # efficacy report, 10k cases per category
python tools/ci.py                # everything CI runs, locally
python tools/make_bulk_samples.py # 1,000 local samples per category into samples/bulk/ (gitignored)
python tools/run_bulk_samples.py  # % per category -> reports/bulk-samples.md (--images adds the slow OCR set)
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every pull request and on pushes to `main`: lint, tests on Linux, Windows and macOS with Python 3.9 and 3.13, efficacy gates and a benchmark. Changes go in through a pull request.

## Credits

Pattern ideas come from Wikipedia's *Signs of AI writing* (WikiProject AI Cleanup; cited, not copied: CC BY-SA), [blader/humanizer](https://github.com/c-b-g-m/blader-humanizer) and [stop-slop](https://github.com/hardikpandya/stop-slop) (MIT), and the [slop-forensics](https://github.com/sam-paech/slop-forensics) method (MIT). Test data: Tatoeba (CC BY 2.0 FR), HC3 (CC BY-SA 4.0), COLING 2025 MGT (Apache-2.0), Wikipedia (CC BY-SA 4.0). Full list: [reference.md](reference.md).

## License

[MIT](LICENSE)
