# Architecture: **ai-to-human**

> Companion to [plan.md](plan.md) (what we build and when) and [reference.md](reference.md) (sources).
> This file covers **how it is built**: system structure, language choice, design patterns, optimization and contracts.
> Status: design only. Nothing is built yet.

---

## 1. The constraint that shapes everything

In a skill, **Claude is the brain and runs on Anthropic's servers**. Our local code only does the **deterministic** work: detect, score, protect facts, verify, and handle files. Claude calls our scripts through the shell, and each call is a new process that prints JSON.

| Where the time and money go per request | Typical cost |
|---|---|
| Claude reading references and rewriting (tokens) | **Seconds and money**: the real cost |
| Each extra round trip between Claude and a script | ~1–3 s of latency |
| Our Python doing the analysis | **< 0.5 s** |

**The bottleneck is tokens and round trips, not CPU.** Every decision below follows from that.

---

## 2. System architecture

### 2.1 Layers

```
┌──────────────────────────────────────────────────────────────────┐
│ L0  Plugin packaging    .claude-plugin/ (marketplace, plugin)    │
├──────────────────────────────────────────────────────────────────┤
│ L1  Orchestration       SKILL.md + references/*.md               │
│                         Claude: workflow, judgment, rewrite,     │
│                         meaning-check layer 2                    │
├──────────────────────────────────────────────────────────────────┤
│ L2  CLI facade          aitoh.py  analyze | verify | pdf |       │
│                         image | doctor     (JSON in → JSON out)  │
├──────────────────────────────────────────────────────────────────┤
│ L3  Core (pure, stdlib) scriptinfo · rules · scorer · protect ·  │
│                         verify            (no I/O, no heavy deps)│
├──────────────────────────────────────────────────────────────────┤
│ L4  Data                rules/*.json  ·  languages.json registry │
│                         (read by scripts only, never by Claude)  │
├──────────────────────────────────────────────────────────────────┤
│ L5  Adapters (optional) PDF:  WeasyPrint | Chromium (Playwright) │
│                         OCR:  Tesseract | PaddleOCR              │
│                         Text: Pillow+RAQM                        │
│                         Semantic: LaBSE+mDeBERTa | Null          │
└──────────────────────────────────────────────────────────────────┘
```

| Layer | Owns | Must not |
|---|---|---|
| **L1 Orchestration** | Workflow order, judgment, rewriting, claim comparison, asking the user | Do counting or pattern matching a script can do deterministically |
| **L2 CLI facade** | Argument parsing, reading files, choosing adapters, JSON output | Contain rules or business logic |
| **L3 Core** | All deterministic logic as pure functions on dataclasses | Import anything outside the standard library, or touch disk or network |
| **L4 Data** | Rules, phrase lists, language registry | Contain code |
| **L5 Adapters** | Wrapping third-party libraries behind ports | Be imported unless their subcommand runs |

### 2.2 Style: **hexagonal (ports and adapters) + functional core / imperative shell**
- The **core** is pure standard-library Python: deterministic, fast to test, nothing to install.
- The core declares **ports** (`typing.Protocol`):

```python
class OcrEngine(Protocol):
    def boxes(self, image_path: str, langs: list[str]) -> list[TextBox]: ...

class PdfRenderer(Protocol):
    def render(self, html: str, out_path: str) -> None: ...

class TextRenderer(Protocol):
    def draw(self, image, box: TextBox, text: str, font: FontSpec) -> None: ...

class SemanticScorer(Protocol):
    def score(self, pairs: list[tuple[str, str]]) -> list[SemanticResult]: ...
```

- **Adapters** implement the ports. Swapping WeasyPrint for Chromium on Windows doesn't touch the core.
- **The shell** (CLI) does the I/O, calls the core, and prints JSON.

### 2.3 Request flow (what calls what)

```mermaid
sequenceDiagram
    participant U as User
    participant C as Claude (SKILL.md)
    participant A as aitoh.py
    participant K as Core (L3)
    participant D as Adapters (L5)

    U->>C: "Make this sound human" + text/file
    C->>A: aitoh analyze --in file --type auto
    A->>K: classify → scriptinfo → rules → score → protect
    K-->>A: findings + score + protected facts + language/tier
    A-->>C: compact JSON (spans, not full text)
    C->>C: decide → rewrite (reads only the needed references)
    C->>A: aitoh verify --original … --rewrite … [--deep]
    A->>K: protected-facts diff (layer 1)
    A->>D: SemanticScorer (layer 3, if installed)
    A-->>C: verdict JSON
    C->>C: layer 2 claim check → repair if FAIL (≤2 loops)
    opt PDF / image output
        C->>A: aitoh pdf | image --rewrite …
        A->>D: render → re-extract → verify
        A-->>C: file path + verify result
    end
    C-->>U: rewrite + change log + verdict + file
```

**Normal request: 2 script calls** (analyze, verify). **With a file output: 3.**

### 2.4 What I deliberately do **not** use
| Avoided | Why |
|---|---|
| Servers, daemons, microservices | A skill is a set of local tools Claude calls; anything long-running is extra work to install and secure |
| Databases | Rules are files, and cache entries are files keyed by hash |
| A plugin framework | A JSON registry and a dictionary of functions do the job |
| Deep class hierarchies, Singleton, Observer | Plain functions and `dataclass`es are simpler and easier to test |

---

## 3. Language choice: **Python**, with Rust only if measured

| | Python | Rust |
|---|---|---|
| Install | **v0.1 needs nothing**: Python is already there for skills | Ship ~6 prebuilt binaries (Win / macOS / Linux × x64 / ARM) |
| Ecosystem | PDF, OCR, image and ML libraries are Python-first | Weak for PDF and OCR; would call into C anyway |
| Trust | Users and Claude can read and patch the scripts | An unsigned binary from GitHub; Windows antivirus may flag it |
| Speed gained | — | Milliseconds on a step that is already < 0.5 s, next to seconds of LLM time |
| Contributors | Native-speaker reviewers can add rules easily | Harder |

**The heavy work already runs in native code:** PyMuPDF and Tesseract (C/C++), OpenCV (C++), Hugging Face tokenizers (Rust). We get native speed without writing native code.

**When Rust gets considered:** only if the Phase 2 measurements ([plan.md §9](plan.md)) show phrase matching as a hot spot, for example tens of thousands of tier-B phrases against very large documents. Even then the change is narrow: **one PyO3/maturin extension** for the matcher, with the pure-Python version kept as a fallback, so v0.1 still needs no install.

**Python version:** 3.9+ (matches the Basic profile in plan.md §9). No dependencies outside the standard library in L2–L4.

---

## 4. Design patterns: which one where

| Pattern | Where | Why | Python form |
|---|---|---|---|
| **Pipeline** (functional core) | Stages inside `analyze` and `verify` | Each stage is pure `data → data`, easy to test, reorder or skip | A list of functions folded over a `Doc` dataclass |
| **Strategy** | Content type (prose / code / plan / slides); PDF renderer; OCR engine; semantic scorer | Same interface, behavior chosen at runtime | A `dict[str, Callable]` or a `Protocol` |
| **Rules as data** (Specification) | Every rule | New rules and languages need **no code**, and each rule carries its citation | JSON entry evaluated by a small rule engine |
| **Registry** | `languages.json`; rule packs found on disk | 113 languages without 113 code branches | JSON file, loaded lazily for each language |
| **Adapter** | Tesseract / PaddleOCR → `TextBox`; WeasyPrint / Chromium → `render()` | Isolates third-party quirks | A thin class per library |
| **Facade** | `aitoh.py` | One stable surface for Claude | `argparse` subcommands |
| **Factory** | Choosing adapters from what's installed | No scattered `if installed` checks | `make_ocr(capabilities)` |
| **Null Object** | `NullSemanticScorer`, `NullOcr` | A missing optional layer returns "skipped + how to install", never a crash | A class returning `status: "skipped"` |
| **Template Method** | Verifiers: extract → compare → verdict | Shared logic for the text, PDF and image checks | A function taking an `extract` hook |

### 4.1 Rules as data: the rule schema
```json
{
  "id": "prose.stock-opener.en-001",
  "kind": "lexicon",              // lexicon | regex | structural
  "applies_to": ["prose", "plan"],
  "languages": ["en"],            // or ["*"] for generic rules
  "patterns": ["in today's fast-paced world", "in the ever-evolving landscape"],
  "severity": "medium",           // low | medium | high
  "fix_hint": "Cut the opener; start with the point.",
  "source": "R§1 Wikipedia Signs of AI writing",   // or "unsourced-heuristic"
  "since": "0.1.0"
}
```
- **lexicon:** matched with Aho-Corasick in one pass. Its time doesn't grow with the size of the list.
- **regex:** precompiled once per process.
- **structural:** a named function in the core (`sentence_length_variance`, `connector_stacking`, `triplet_lists`, `english_skeleton_signals`), with its parameters taken from JSON.
- **CI check:** every rule must have a `source`. Rules marked `unsourced-heuristic` are allowed but shown as such in reports.

### 4.2 Language registry (`languages.json`)
```json
"hi": {
  "name": "Hindi", "scripts": ["Deva", "Latn-romanized"],
  "tier": "A", "negation": "lexical",
  "negation_words": ["नहीं", "न", "मत"], "modals": ["चाहिए", "सकता", "सकती"],
  "rtl": false, "spaces": true,
  "sentence_end": ["।", "॥", "?", "!"],
  "fonts": ["Noto Sans Devanagari"], "tesseract": "hin",
  "corpus": ["cc100:hi", "cc100:hi_rom"]
}
```

---

## 5. Optimization, in order of payoff

| # | Lever | Effect |
|---|---|---|
| 1 | **Phrase lists never enter Claude's context.** The script matches them and returns only the hits. | The largest token saving; tier-B lists can hold thousands of entries |
| 2 | **One script call per stage.** `analyze` does classify, language, rules, score and protect in a single pass. | 2–3 round trips per request instead of 5–6 |
| 3 | **Load references only as needed.** Short SKILL.md; load only the content-type file plus one language file. | Small fixed token cost |
| 4 | **Compact JSON.** Spans with line and column numbers, never the full text echoed back. | Fewer output tokens |
| 5 | **Aho-Corasick** multi-pattern matching instead of N regexes | Matching time stays flat however long the list gets |
| 6 | **Lazy imports.** torch, cv2 and weasyprint load only inside their subcommand. | `analyze` starts in ~50 ms |
| 7 | **Batching for `--deep`.** Load the models once, score all sentence pairs in one batch. | 15–20 s load paid once per call, not per pair |
| 8 | **Cache by content hash** (OCR, PDF extraction, `--deep` scores) in a user cache directory | Re-runs are instant |
| 9 | **Split large documents by section,** with protected facts and verification per section | Bounded prompt size; a 50-page PDF isn't one huge rewrite |
| 10 | **Determinism:** sorted output, no randomness, stable IDs | Results can be cached; golden-file tests work |

**Measure before optimizing further:** plan.md §8 and §9 define the measurement setup (8 GB, 4 cores, no GPU).

---

## 6. Contracts

### 6.1 CLI
```
aitoh analyze --in <file|-> [--type auto|prose|code|plan|slides] [--lang auto|<iso>]
aitoh verify  --original <file> --rewrite <file> [--deep]
aitoh pdf     --in <pdf> --rewrite <json> --mode a|b --out <pdf>
aitoh image   --in <img> --rewrite <json> --out <png>
aitoh doctor  [--files] [--deep] [--lang hi,ta,ar]
```
- Output: one JSON object on **stdout**. Logs go to **stderr**. Exit codes: 0 ok, 1 verification failed, 2 bad input, 3 missing dependency (with the `doctor` hint).
- Entry point: `python -I scripts/aitoh.py …`. Because `-I` (isolated mode) leaves the script's own directory off `sys.path`, `aitoh.py` adds its package directory explicitly. Isolated mode stops a stray `json.py` in the user's working directory from being imported.

### 6.2 `analyze` output (schema v1, shortened)
```json
{
  "schema": 1,
  "segments": [{
    "id": "s1", "type": "prose", "span": [1, 42],
    "language": {"code": "hi", "script": "Deva", "confidence": 0.93, "tier": "A", "romanized": false},
    "score": 4.2, "threshold": 3.0, "decision": "rewrite",
    "findings": [{"rule": "prose.closing-summary.generic-002", "line": 18, "col": [0, 64],
                  "severity": "medium", "fix_hint": "…", "source": "R§9 CSSN"}],
    "protected": {"numbers": ["२०२४", "18%"], "dates": [], "urls": [], "negations": 3,
                  "modals": ["चाहिए"], "quotes": [], "entities": ["दिल्ली"]},
    "negation_check": "lexical"
  }],
  "warnings": []
}
```

### 6.3 `verify` output
```json
{
  "schema": 1,
  "verdict": "PASS",                  // PASS | REVIEW | FAIL
  "layer1": {"status": "pass", "lost": [], "changed": [], "added": []},
  "layer3": {"status": "skipped", "hint": "pip install -r scripts/requirements-deep.txt"},
  "placeholders_exempt": 2
}
```
Layer 2 (claims) is done by Claude, and its result is merged into the user-facing report, not into this JSON.

### 6.4 Versioning
- `schema` is a number that increases with any **breaking** change. SKILL.md states which schema it expects, and the CLI refuses a mismatch with a clear message.
- Rule packs and tier-B lists carry `"built"` and `"models"` fields (plan.md §7).

---

## 7. Code layout

```
skills/ai-to-human/
├── SKILL.md                          # L1: workflow; tells Claude which aitoh command to run
├── references/                       # L1: read by Claude, only as needed
│   ├── prose.md  code.md  plans.md  slides.md
│   ├── meaning-check.md  outputs.md
│   └── languages/_generic.md  en.md  hi.md  zh.md
└── scripts/
    ├── aitoh.py                      # L2 facade: argparse subcommands, sys.path setup, JSON out
    ├── aitoh/
    │   ├── core/                     # L3: standard library only, pure
    │   │   ├── model.py              #   dataclasses: Doc, Segment, Finding, Protected, Verdict
    │   │   ├── classify.py           #   content-type strategy
    │   │   ├── scriptinfo.py         #   scripts, Zawgyi, digits, sentence split, romanized Indic
    │   │   ├── rules.py              #   rule engine: lexicon (Aho-Corasick) | regex | structural
    │   │   ├── structural.py         #   named structural checks
    │   │   ├── score.py              #   severity weighting, threshold decision
    │   │   ├── protect.py            #   protected-fact extraction (layer 1 input)
    │   │   └── verify.py             #   layer-1 diff + verdict (template-method style)
    │   ├── ports.py                  #   Protocols: OcrEngine, PdfRenderer, TextRenderer, SemanticScorer
    │   ├── adapters/                 # L5: lazily imported
    │   │   ├── pdf_weasy.py  pdf_chromium.py  pdf_extract.py
    │   │   ├── ocr_tesseract.py  ocr_paddle.py
    │   │   ├── text_pillow.py  inpaint_cv.py
    │   │   ├── semantic_deep.py  null.py
    │   │   └── factory.py            #   picks adapters from capabilities
    │   ├── doctor.py
    │   ├── cache.py                  #   content-hash cache in the user cache dir
    │   └── data/                     # L4: read by scripts only
    │       ├── languages.json
    │       └── rules/
    │           ├── prose.generic.json  code.json  plans.json  slides.json
    │           ├── en.json  hi.json  zh.json        # tier A machine rules
    │           └── tierb/<iso>.json                  # generated phrase lists
    ├── requirements-output.txt       # [files]
    └── requirements-deep.txt         # [deep]
tools/                                # maintainers only, not shipped in the skill
└── build_phrase_list.py              # tier-B builder (API + corpus)
tests/                                # pytest: unit + golden files
evals/                                # skill-creator evals + fixtures
```

### 7.1 Script names in plan.md → CLI subcommands
| plan.md name | Becomes |
|---|---|
| `detect_tells.py` | `aitoh analyze` (`core/classify`, `rules`, `structural`, `score`, `protect`) |
| `check_meaning.py` | `aitoh verify` (`core/verify` + `adapters/semantic_deep`) |
| `scriptinfo.py` | `aitoh/core/scriptinfo.py` |
| `make_pdf.py` | `aitoh pdf` (`adapters/pdf_*`) |
| `edit_image.py` | `aitoh image` (`adapters/ocr_*`, `inpaint_cv`, `text_pillow`) |
| `doctor.py` | `aitoh doctor` |
| `build_phrase_list.py` | `tools/build_phrase_list.py` (not shipped in the skill) |

### 7.2 Two kinds of knowledge, kept apart
| `references/*.md` | `aitoh/data/*.json` |
|---|---|
| Read by **Claude** | Read by **scripts** |
| Judgment: how to rewrite, tone, examples | Matching: phrases, regexes, thresholds |
| Small, loaded only as needed | Can be large (tier-B lists); **never** enters the context |

---

## 8. Error handling and graceful degradation
| Situation | Behavior |
|---|---|
| Optional layer missing (`[files]`, `[deep]`) | Null adapter → `status: "skipped"` + install hint; the workflow continues |
| Language confidence < 0.6 | `analyze` returns the candidate languages; SKILL.md tells Claude to ask the user |
| RAQM shaping missing for a complex script | `image` refuses (exit 3) rather than draw broken text |
| Rendered PDF or image fails re-extraction | Exit 1; the file is not handed over; the report shows the mismatch |
| Unreadable or corrupt input | Exit 2 with the reason |
| A bug in a single rule | The rule engine isolates it: that rule is reported as `errored`, and the others still run |

---

## 9. Testing architecture
- **Unit (core):** pure functions, so plain asserts with no mocks. Covers every script, digit normalization, sentence splitting, RTL text and negation routing.
- **Golden files:** `fixtures/<case>/input.*` → `expected.analyze.json`, `expected.verify.json`. Any change in behavior shows up as a diff in review.
- **Adapter contract tests:** the same test suite runs against every adapter behind a port (WeasyPrint and Chromium; Tesseract and PaddleOCR) and is skipped when that adapter isn't installed.
- **Rule-pack validation:** a JSON-schema check plus "every rule has a `source`" in CI.
- **Performance:** a benchmark job records peak RAM and time for the fixed fixtures (feeds plan.md §9).
- **CI matrix:** Windows, macOS and Linux × Python 3.9 and 3.12; `[files]` only on the runners where Tesseract is installed.

---

## 10. Security and privacy
- **No network** in L2–L4. The only outbound calls are the **optional** AI image-edit mode (off by default; asks every time) and the maintainer-only tier-B builder.
- **No telemetry.**
- The cache stores hashes and derived results in the user's cache directory, and can be cleared with `aitoh doctor --clear-cache`.
- Running with `python -I` stops modules in the user's working directory from being imported by accident.
- User files are never written in place. Output always goes to a new path.

---

## 11. Decisions log
| # | Decision | Alternatives rejected | Revisit when |
|---|---|---|---|
| D1 | Python 3.9+, standard-library core | Rust binary, Node | Phase 2 measurements show a hot spot in the core |
| D2 | Hexagonal + functional core | Layered OOP, plugin framework | — |
| D3 | Rules as JSON data with citations | Rules hard-coded in Python | — |
| D4 | One CLI facade with subcommands | Separate scripts | — |
| D5 | Aho-Corasick for lexicon rules | One regex per phrase | — |
| D6 | WeasyPrint primary, Chromium fallback | reportlab (no complex-script shaping) | — |
| D7 | No daemon; batch work per call | A persistent model server for `--deep` | `--deep` becomes a default rather than opt-in |
| D8 | **PDF engine: headless Chromium (Playwright)**, PyMuPDF Story as fallback | WeasyPrint (GTK pain on Windows); MuPDF Story only | Measured 2026-12-05: MuPDF draws Devanagari correctly but its text layer garbles clusters (परीक्षण → "परीƗण"), breaking copy/paste and verification. Chromium: ≥ 99.65 % re-extract similarity in all 8 languages |
| D9 | **OCR: EasyOCR** (pip-only, CPU) | Tesseract (needs a system install; the Windows installer needs admin/UAC) | If Tesseract is present, add it as a second adapter behind the same port |
| D10 | **Text drawing on images: Chromium overlay**, not Pillow | Pillow + RAQM | Pillow's Windows wheels ship without RAQM, so Devanagari breaks (क्ष → क्‌ष, misplaced ि). Font size and weight are recovered by rendering the original OCR text into the box |
