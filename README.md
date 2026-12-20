# ai-to-human

**A Claude skill that rewrites AI-sounding text so it reads like a careful human wrote it, and proves nothing important changed.**

Prose, code comments, project plans, PDFs and slide images · English (US/UK), Hindi, Marathi, Spanish, French, Portuguese, Chinese, Japanese, plus basic support for 100+ more languages · runs on an ordinary laptop, no GPU.

```
Before  In today's fast-paced digital landscape, remote work has emerged as a transformative force…
        It is important to note that… Moreover… Furthermore… In conclusion, remote work is not just
        a trend; it is a fundamental shift… Our team of 12 people moved to remote work in March 2024.

After   Our team of 12 people moved to remote work in March 2024.
        Remote work gives people more control over their hours… The downsides are real…

        AI-tell score 10.6 → 0.0 · Meaning check: 12 people ✓  March 2024 ✓  no claims added or dropped
```

## Why another "humanizer"?

Good prose humanizers already exist ([blader/humanizer](https://github.com/c-b-g-m/blader-humanizer), [stop-slop](https://github.com/hardikpandya/stop-slop)). This one covers what they don't:

| | Existing skills | ai-to-human |
|---|---|---|
| English prose | ✓ | ✓ |
| **Code** comments and docstrings (behaviour never changes) | – | ✓ |
| **Plans** (asks for missing owners and dates, never invents them) | – | ✓ |
| **Other languages** (Hindi, Marathi, Chinese, Japanese…; 100+ at a basic level) | – | ✓ |
| **Meaning check**: numbers, dates, names, links, negations and must/may verified | – | ✓ |
| **PDF in → PDF out**, **image text replacement** | – | ✓ |

It improves writing quality. It is **not** a detector-evasion tool, and it never claims to prove who wrote something: AI detectors are unreliable and biased against non-native writers ([reference.md §3](reference.md)).

## Install

In Claude Code:

```
/plugin marketplace add HemantVarhekar/AIToHumanSkills
/plugin install ai-to-human@ai-to-human
```

Then just ask: *"make this sound less like AI"*, *"clean up the comments in utils.py"*, *"humanize this plan"*, *"rewrite this Hindi paragraph so it sounds natural"*, *"rewrite the text on this slide"*.

The core needs only Python 3.9+. Optional extras:

| Profile | Adds | Install |
|---|---|---|
| **Basic** | Prose, code, plans; meaning check | nothing |
| **Files** | PDF in/out, image text replacement | `pip install -r skills/ai-to-human/scripts/requirements-output.txt` then `python -m playwright install chromium` (CPU-only torch for OCR: see the file) |

Run `python skills/ai-to-human/scripts/aitoh.py doctor --files` to see exactly what's missing and the command to fix it.

Sample files to try it on, with the result to expect for each: [samples/TRY-IT.md](samples/TRY-IT.md).

### Always-on mode (optional, Claude Code only)

A skill runs when Claude decides your request needs it. To apply the rules to every reply, add two things:

1. **Writing rules** in your user-level `~/.claude/CLAUDE.md`. Copy [always-on-rules.md](skills/ai-to-human/references/always-on-rules.md) into it. Claude then writes that way from the first draft.
2. **A Stop hook** that checks each finished reply with the stdlib analyzer (about 0.4 s). If the prose shows two or more writing tells over the threshold, Claude gets the findings and rewrites that reply once. It never asks twice in a row, skips code blocks, tables and replies under 60 words, ignores plan-structure rules (a bulleted reply is not a project plan), and lets the reply through on any error. Add to `~/.claude/settings.json`:

```json
"hooks": {
  "Stop": [{ "hooks": [{ "type": "command", "timeout": 20,
    "command": "python -I \"<home>/.claude/skills/ai-to-human/scripts/stop_hook.py\"" }] }]
}
```

Use the path where the skill is installed. `AITOH_STOP_HOOK=report` only shows the score; `AITOH_STOP_HOOK=off` turns it off. Measured on the local sample set: it sends back 59 % of real ChatGPT English answers and 78 % of Chinese ones, and 1.3 % / 3.7 % of human English / Chinese text. On 33 real Claude Code replies from one long working session it sent back none. Claude.ai chat has no hooks: paste the rules into your profile preferences instead.

## How it works

1. **Analyze**: content type, language and script, AI-style patterns (each rule cites its source), a score, and the facts that must not change. One script call, standard library only.
2. **Decide**: if it already reads human, it says so and leaves it alone.
3. **Rewrite**: Claude, guided by per-type and per-language references. Never invents facts; missing details become `[TODO]`s or questions.
4. **Meaning check**: layer 1 (script) compares numbers in any script's digits, dates, names, links, quotes, negations and must/may; layer 2 (Claude) compares claims. A semantic layer 3 is planned for v0.2.
5. **Report**: rewrite, what changed, verdict, language tier.

Details: [plan.md](plan.md) (what and why), [architecture.md](architecture.md) (how), [reference.md](reference.md) (sources).

## Languages

| Tier | Meaning | Languages |
|---|---|---|
| **A-draft** | Curated rules + examples, **not yet reviewed by native speakers** | English (US/UK), Hindi, Marathi, Spanish, French, Portuguese, Chinese, Japanese |
| **C** | Generic structural rules + full script, digit and sentence handling | 106 more, including all 22 scheduled Indian languages and the world top 100 |

Native speakers: reviews that promote a language to tier A are very welcome (open an issue).

## Results

See [reports/efficacy.md](reports/efficacy.md) (generated by `python tools/eval.py`, ≥10,000 cases per category; thresholds calibrated on held-out human text) and [reports/external-detectors.md](reports/external-detectors.md).

| What | Cases | Result |
|---|---|---|
| Meaning check catches a changed fact (number, date, link, name, must→may, negation) | 7,000 traps, 8 languages | **98.2 % FAIL · 100 % surfaced** (FAIL or REVIEW) |
| …and doesn't fail a faithful rewrite | 3,000 | **100 % not failed** (95.8 % clean PASS) |
| Language ID (8 languages + US/UK English) | 10,000 + 10,000 | **98.3 %** · **99.5 %** |
| Sentence splitting, any script / digits in 31 scripts / CJK numerals | 10,000 each | **99.2 %** · **100 %** · **100 %** |
| Content type (prose / code / plan) | 10,000 | **98.3 %** |
| AI-style English prose flagged (HC3 ChatGPT answers, held-out) | 10,000 | **63.2 %** at 6.8 % human false positives (AUC 0.82) |
| AI-style Chinese prose flagged (HC3-Chinese, held-out) | 4,798 | **79.3 %** at 11.4 % human false positives (AUC 0.89) |
| Newer models' English flagged (COLING 2025 dev split: GPT-4o / Llama-3-70B / Gemma-2-9B, [bulk run](reports/bulk-samples.md)) | 1,000 each | **72.4 % · 52.6 % · 54.4 %** (were 49.0 · 41.2 · 38.4 %), human text from the same tasks 8.0 % wrongly flagged |
| GPT-3 / GPT-3.5 Chinese flagged (COLING 2025, Baike/Web QA) | 1,000 | **49.9 %**, matching human text 4.4 % wrongly flagged |
| Human Wikipedia text wrongly flagged (8 languages) | 2,700 | **0.6–3.4 %** |
| PDF rebuild: text re-extracted intact (8 languages) | 8 docs | **≥ 99.65 %** similarity, numbers 100 % |
| Human code wrongly flagged: Python stdlib / JDK 21 Java / hand-written npm JavaScript | 1,000 each | **4.0 % · 1.3 % · 4.3 %** |
| Image text replacement re-read by OCR (8 languages, [bulk run](reports/bulk-samples.md)) | 1,000 slides | **100 %** pass the re-read check · **95.1 %** strict pass |
| Core speed / memory (10 pages) | | **0.35 s · 22 MB** |

How to read the detection rows: the goal is deciding *whether a rewrite is worth it*, not proving authorship. Code and plan detection score 100 % only because their AI samples are synthetic. Treat those as smoke tests, not evidence.

The COLING rows are the closest thing here to real-world accuracy: real output from 2024 models, scored on rows that the phrase list was not mined from (`python tools/fetch_data.py coling coling-train`, then `python tools/mine_phrases.py en --coling`). About half of Llama-3 and Gemma-2 text still passes, partly because it was prompted to imitate a style (a child's voice, WikiHow's format).

To measure it on what today's AI tools write, use the prompt pack in [samples/real-ai/PROMPTS.md](samples/real-ai/PROMPTS.md): 20 everyday prompts in each of the 8 languages. Paste them into ChatGPT, Gemini or any other tool, save the answers under `data/real-ai/<tool>/<lang>/`, and run `python tools/score_real_ai.py`.

## Limits

- Code rules are tested on Python, Java and JavaScript (1,000 human and 1,000 AI-style samples each). Other languages are recognised by file extension and get the same comment rules, untested.
- Style patterns are evidence, not proof of authorship. Human writers can trigger them, especially in formal registers.
- Tier-A-draft languages are unreviewed; Japanese has no published source for AI tells yet.
- The meaning check's layer 1 can't see negation built into verbs (Japanese, Tamil, Turkish…) or names at the start of a sentence; layer 2 (Claude's claim check) covers those.
- Image editing suits slides, screenshots and posters, not stylized, handwritten or photographed text. OCR misreads numbers, so Claude cross-checks them. The re-read check forgives known OCR mix-ups (O for 0; ₹ read as २, ३ or र; a thousands comma read as a space or a period) and re-reads number lines at 2× size; a number it still can't read back gives `check-numbers`, which means "look at the preview", not "wrong".
- When a line in the image wraps, its next line is replaced with it, and any old text OCR still finds after the edit fails the check.
- New PDFs are clean re-layouts of the rewritten text, not pixel copies of the original design.
- Video and audio are out of scope.

## Development

```
python tools/fetch_data.py        # public test data (Tatoeba, HC3, Wikipedia, COLING 2025, stdlib/JDK/npm code) into data/ (gitignored)
python -m pytest -q               # unit + golden tests (AITOH_SLOW=1 adds OCR end-to-end)
python tools/eval.py              # efficacy report, 10k cases per category
python tools/ci.py                # everything CI runs, locally
python tools/make_bulk_samples.py # 1,000 local samples per category into samples/bulk/ (gitignored)
python tools/run_bulk_samples.py  # % per category -> reports/bulk-samples.md (--images adds the slow OCR set)
```

CI: [.github/workflows/ci.yml](.github/workflows/ci.yml) (lint · 3 OS × Python 3.9/3.13 · efficacy gates · benchmark).

## Credits

Pattern ideas from Wikipedia's *Signs of AI writing* (WikiProject AI Cleanup; cited, not copied: CC BY-SA), [blader/humanizer](https://github.com/c-b-g-m/blader-humanizer) and [stop-slop](https://github.com/hardikpandya/stop-slop) (MIT), and the [slop-forensics](https://github.com/sam-paech/slop-forensics) method (MIT). Test data: Tatoeba (CC BY 2.0 FR), HC3 (CC BY-SA 4.0), COLING 2025 MGT (Apache-2.0), Wikipedia (CC BY-SA 4.0). Full list: [reference.md](reference.md).

## License

MIT
