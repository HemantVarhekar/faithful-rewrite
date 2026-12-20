# Try ai-to-human on sample files

Every file in this folder was written to sound machine-made, except `text/human-control.txt`, which should
come back clean. The texts are made up; no real people or companies.

| Folder | What's inside |
|---|---|
| `text/` | AI-sounding prose in en (blog, email), hi, mr, es, fr, pt, zh, ja, plus one human-written control |
| `code/report_utils.py` | Python with typical AI tells: an attribution comment, "Step 1" comments, a swallowed exception, emoji output |
| `code/ReportService.java`, `code/report-utils.js` | The same tells in Java and JavaScript, plus "This method is used to…" Javadoc/JSDoc and generic names (`processData`, `handleData`) |
| `plan/launch-plan.md` | A generic project plan: no owners, stock risks, equal-length phases, an "X%" metric |
| `slides/q3-review-outline.md` | A slide outline with topic-label headlines and filler bullets |
| `meaning/` | One original and two rewrites. One keeps the facts; one quietly breaks six of them |
| `pdf/` | `en-policy-memo.pdf` (with a table), `hi-school-notice.pdf` (Hindi) |
| `images/` | `en-poster.png`, `hi-banner.png`, `es-slide.png`, plus seven slides (en, fr, pt, zh, hi, mr, ja) that each hit a known OCR trap; every slide except the banner and es-slide has a ready-made edits file |

## Way 1: ask Claude (the real experience)

Add the plugin once in Claude Code: `/plugin marketplace add HemantVarhekar/faithful-rewrite`, then
`/plugin install ai-to-human@ai-to-human`. Clone the repo too
(`git clone https://github.com/HemantVarhekar/faithful-rewrite`) so the sample files are on your machine, and
open Claude Code in that folder. Then try prompts like these:

- "Make `samples/text/en-blog.txt` sound like a person wrote it. Keep every fact."
- "हिंदी वाला लेख `samples/text/hi-article.txt` इंसानी लहजे में दोबारा लिखो।"
- "Clean up the comments in `samples/code/report_utils.py`. Don't change what the code does."
- "Clean up the comments in `samples/code/ReportService.java`." (or `report-utils.js`)
- "Tighten `samples/plan/launch-plan.md`."
  It should ask you for owners and a real metric instead of inventing them.
- "Rewrite `samples/pdf/en-policy-memo.pdf` so it reads naturally and give me a new PDF."
- "Rewrite the text on `samples/images/hi-banner.png` and give me the edited image."

What to check in each answer:
- The report shows the score before and after.
- It shows a meaning-check verdict (PASS / REVIEW / FAIL).
- For PDFs and images, you get a file to download.

## Way 2: run the checker yourself

Run these from the cloned `faithful-rewrite` folder in PowerShell. Run this line first so Hindi, Chinese and
Japanese print correctly:

```powershell
$env:PYTHONIOENCODING = "utf-8"; $env:PYTHONWARNINGS = "ignore"
```

### 1. Score text for AI tells

```powershell
python -I skills\ai-to-human\scripts\aitoh.py analyze --in samples\text\en-blog.txt
```

Swap in any file from `text/`, `code/`, `plan/` or `slides/`. In the JSON, look at `score`, `threshold`,
`decision` (`rewrite` or `keep`) and each finding's `rule`, `match` and `fix_hint`.

### 2. Check that a rewrite kept the meaning

```powershell
python -I skills\ai-to-human\scripts\aitoh.py verify --original samples\meaning\original.txt --rewrite samples\meaning\rewrite-faithful.txt
```

```powershell
python -I skills\ai-to-human\scripts\aitoh.py verify --original samples\meaning\original.txt --rewrite samples\meaning\rewrite-broken.txt
```

The first should print `PASS` (exit code 0). The second should print `FAIL` (exit code 1) and list all six
changes:
- $48,500 became $45,800
- June became July
- the URL changed
- "Priya Sharma" was dropped
- "has not approved" became "has approved"
- "must" became "may"

Try your own: copy any sample, rewrite it by hand, and run `verify` on the pair.

### 3. PDF: pull out the text, rewrite it, build a new PDF

```powershell
python -I skills\ai-to-human\scripts\aitoh.py pdf extract --in samples\pdf\en-policy-memo.pdf --out out\memo.txt
```

Edit `out\memo.txt` (or let Claude do it) and save it as `out\memo.rewrite.md`. Then:

```powershell
python -I skills\ai-to-human\scripts\aitoh.py verify --original out\memo.txt --rewrite out\memo.rewrite.md
```

```powershell
python -I skills\ai-to-human\scripts\aitoh.py pdf build --in out\memo.rewrite.md --lang en --title "Remote Work Policy" --out out\memo.pdf
```

`verify.status: pass` means the text inside the new PDF matches what you wrote, numbers included.

### 4. Image: read the text, replace it, check the result

```powershell
python -I skills\ai-to-human\scripts\aitoh.py image extract --in samples\images\en-poster.png --lang en --out out\poster.ocr.json
```

```powershell
python -I skills\ai-to-human\scripts\aitoh.py image build --in samples\images\en-poster.png --lang en --regions out\poster.ocr.json --edits samples\images\en-poster.edits.json --out out\poster.png
```

Open `out\poster.before-after.png` to compare the original and the edit side by side. For `hi-banner.png` or
`es-slide.png`:
1. Run `extract` with `--lang hi` or `--lang es`.
2. Copy `en-poster.edits.json`.
3. Match the `ids` to the lines that `extract` printed.

#### One slide per language and per known OCR trap

Each slide below has a ready-made edits file. Change `$n` and `$l` to try another one:

```powershell
$n = "fr-wrapped-title"; $l = "fr"; python -I skills\ai-to-human\scripts\aitoh.py image extract --in samples\images\$n.png --lang $l --out out\$n.ocr.json; python -I skills\ai-to-human\scripts\aitoh.py image build --in samples\images\$n.png --lang $l --regions out\$n.ocr.json --edits samples\images\$n.edits.json --out out\$n.png
```

| `$n` | `$l` | What it tests | Expected `status` | Look at in `out\$n.before-after.png` |
|---|---|---|---|---|
| `en-slide-wrapped` | en | Title wraps onto two lines | pass | No piece of the old title's second line is left |
| `fr-wrapped-title` | fr | Same, in French ("globale" on line 2) | pass | "globale" is gone; the gap under the title is expected |
| `pt-slide` | pt | Wrapped title, Portuguese | pass | Title bold, bullets regular |
| `zh-comma-as-period` | zh | OCR reads "7,250元" as "7.250元" | pass | Budget line says 7,250元 |
| `hi-rupee-as-3` | hi | OCR reads ₹ as ३ ("३४8,०००" for ₹48,000) | pass | Budget line says ₹48,000 |
| `mr-rupee-as-ra` | mr | OCR reads ₹ as the letter र | pass | Budget line says ₹1,20,000 |
| `ja-two-unreadable` | ja | OCR reads the 2 in "2つ" as "?" | check-numbers | "まず2つ" is drawn correctly; the check stays cautious on purpose |

`check-numbers` means the picture should be looked at, not that it is wrong: OCR could not read a number back, and
the tool will not guess a digit it did not see.

The first image run downloads the OCR model (about 100 MB), so it is slow. Later runs take about 15–20
seconds on a CPU.

### 5. Is everything installed?

```powershell
python -I skills\ai-to-human\scripts\aitoh.py doctor --files
```

## What you should see (measured on 2026-12-08)

| Sample | Score | Threshold | Decision | Main findings |
|---|---|---|---|---|
| text/en-blog.txt | 12.3 | 1.0 | rewrite | 16 (stock opener, "delve", hedges, summary closer) |
| text/en-email.txt | 2.6 | 1.0 | rewrite | 2 |
| text/human-control.txt | 0.0 | 1.0 | **keep** | none |
| text/hi-article.txt | 3.5 | 1.0 | rewrite | 4 |
| text/mr-article.txt | 2.9 | 1.0 | rewrite | 3 |
| text/es-post.txt | 12.6 | 1.0 | rewrite | 7 |
| text/fr-note.txt | 10.0 | 1.0 | rewrite | 6 |
| text/pt-post.txt | 14.3 | 1.0 | rewrite | 7 |
| text/zh-report.txt | 18.9 | 2.88 | rewrite | 9 |
| text/ja-memo.txt | 8.9 | 1.0 | rewrite | 4 |
| code/report_utils.py | 18.2 | 1.0 | rewrite | 14 (all 6 code tells) |
| code/ReportService.java | 17.65 | 1.0 | rewrite | 14 (8 rules, incl. Javadoc boilerplate, `e.printStackTrace()`, `processData`) |
| code/report-utils.js | 21.53 | 1.0 | rewrite | 16 (8 rules, incl. JSDoc boilerplate, `catch {}`, `.catch(() => {})`, `handleData`) |
| plan/launch-plan.md | 6.9 | 1.0 | rewrite | 9 (no owners, "X%" target, equal 4-week phases, stock risks, generic actions) |
| slides/q3-review-outline.md | 6.4 | 3.0 | rewrite | 5 |

| Other checks | Result |
|---|---|
| meaning/rewrite-faithful | PASS |
| meaning/rewrite-broken | FAIL, all 6 changes caught |
| pdf/hi-school-notice → rewrite → new PDF | similarity 1.0, no numbers lost; verify PASS |
| images/en-poster → edits → new image | pass, 96% of the new text read back correctly |

The three misses these samples first showed are fixed (2026-12-08): "by X%" is flagged as a placeholder metric,
phases written as "Weeks 1-4, 5-8…" count as equal phases, and a Hindi or Marathi word right before "।" (such as
"होगा।") is now counted, so the Hindi notice rewrite passes.

## 1,000 samples per category

For a bigger run, build the local set (about 29,000 files, kept out of git) and score it:

```powershell
python -I tools\make_bulk_samples.py
```

```powershell
python -I tools\run_bulk_samples.py
```

Add `--images` to include the 1,000 slide images. OCR makes that part take hours on a CPU. The results go to
`reports\bulk-samples.md`, with one row per category.

## Rebuilding the PDFs and images

```powershell
python -I samples\make_samples.py
```
