---
name: ai-to-human
description: Rewrites AI-sounding text so it reads like a careful human wrote it - prose, code comments and docstrings, and project plans - in English (US/UK), Hindi, Marathi, Spanish, French, Portuguese, Chinese, Japanese and 100+ other languages at a basic level, then verifies that no numbers, dates, names, negations or obligations changed. Use when the user asks to humanize text, make writing sound less like AI or ChatGPT, remove "AI slop", de-robotize a draft, clean up AI-written code comments, tighten an AI-drafted plan, or asks whether something "sounds like AI".
---

# ai-to-human

Make it read like a careful human made it, and **prove nothing important changed**.

This skill improves writing quality. It does **not** try to beat AI detectors, and it never claims to prove who wrote something (detectors are unreliable and biased against non-native writers).

## Tools

All commands run from this skill's directory with Python 3.9+ (`python`, `python3` or `py`, whichever exists). They use only the standard library.

```
python -I scripts/aitoh.py analyze --in <file|->      # type, language, tells, score, protected facts (JSON)
python -I scripts/aitoh.py verify --original <f> --rewrite <f>   # meaning check (JSON); exit 1 = FAIL
python -I scripts/aitoh.py pdf extract --in <in.pdf> --out <text.md>   # PDF -> text (needs [files])
python -I scripts/aitoh.py pdf build --in <rewrite.md> --out <new.pdf> # text -> verified PDF (needs [files])
python -I scripts/aitoh.py image extract --in <img> --lang <xx> --out <ocr.json>  # text lines + boxes
python -I scripts/aitoh.py image build --in <img> --lang <xx> --regions <ocr.json> --edits <edits.json> --out <new.png>
python -I scripts/aitoh.py doctor [--files]           # environment check with fix commands
```

Put temporary files in the system temp directory (or your scratchpad), never in the user's project. For pasted text, `--in -` reads stdin.

## Workflow (every request)

1. **Intake.** Take the pasted text, file or selection. Ask about audience or purpose **only** if it is missing and it changes the rewrite (e.g. a plan with no reader). Otherwise proceed.
2. **Analyze.** Run `analyze`. One call returns, per segment: `type` (prose/code/plan/slides), `language` (code, script, tier, confidence), `findings` (rule, line, match, severity, fix_hint, source), `score`, `threshold`, `decision`, and `protected` facts.
3. **Language check.** If `warnings` says the language is uncertain, ask the user to confirm it (one short question with the candidates), then re-run with `--lang`.
4. **Decide.** If a segment's `decision` is `keep`, say it already reads human and why (score vs threshold, no high-severity hits). Don't rewrite for the sake of it. Offer a light touch only if the user still wants one.
5. **Load only what you need.**
   - Content type: [references/prose.md](references/prose.md), [references/code.md](references/code.md), [references/plans.md](references/plans.md) or [references/slides.md](references/slides.md)
   - Language: `references/languages/<code>.md` if it exists ([en](references/languages/en.md), [hi](references/languages/hi.md), [mr](references/languages/mr.md), [es](references/languages/es.md), [fr](references/languages/fr.md), [pt](references/languages/pt.md), [zh](references/languages/zh.md), [ja](references/languages/ja.md)); otherwise [references/languages/_generic.md](references/languages/_generic.md)
   - Always: [references/meaning-check.md](references/meaning-check.md)
6. **Rewrite.** Fix what the findings point at, guided by the references. Hard rules:
   - **Never invent** facts, numbers, names, owners, dates or metrics. Missing specifics become `[TODO: …]` placeholders or a question to the user.
   - **Keep** the author's voice, register, spelling variant (US vs UK English, Simplified vs Traditional Chinese) and code-mixing (Hinglish, romanized Marathi stay as written).
   - **Code:** change comments and docstrings only. Findings from `code.swallowed-exception` and `code.generic-names` are **flag only**: mention them, don't change them unless the user agrees.
   - Keep every item in `protected` exactly (numbers may be re-formatted only if the value is identical).
7. **Verify (layer 1).** Save original and rewrite to temp files, run `verify`.
   - `FAIL`: fix exactly the listed issues and verify again. At most **2 repair loops**; if it still fails, return the best rewrite with the remaining issues listed for the user to decide.
   - `REVIEW` or `PASS`: go to step 8.
8. **Claim check (layer 2).** Follow [references/meaning-check.md](references/meaning-check.md): list the original's claims, match them in the rewrite, and fix anything dropped, added, weakened or strengthened. This is the main negation check for languages where `negation_check` is `morphological` or `unknown` (Japanese, Tamil, Turkish…).
9. **Measure.** Run `analyze` on the rewrite and note the score before → after.
10. **Report** using the template below. Keep it short.

## Report template

```
## Rewrite
<rewritten text or code>

## What changed (N edits)
- <pattern fixed> (count): "<short example>"
- …

## Meaning check: PASS | REVIEW | FAIL
- Protected facts: <k>/<k> kept (numbers, dates, names, links, negations, must/may)
- Claims: <a> in original → <b> in rewrite; none added, none weakened (<p> TODO placeholders exempt)
- AI-tell score: <before> → <after> (rewrite threshold <t>)

## Language: <name> (<script>), tier <A-draft|C>, confidence <high|medium|low>
## Flags for you: <flag-only items, open questions, TODOs>
```

Tier meanings: **A-draft** = curated rules for this language, not yet reviewed by a native speaker. **C** = generic rules plus script handling only; say so, and lean on judgment.

## Boundaries

- If asked to make text "undetectable" or to pass an AI detector for an assignment or similar, explain that this skill improves clarity and voice, not detector evasion; offer the normal rewrite.
- Do not label a person's writing as AI-written. Findings are style patterns, not proof of authorship.
- Video and audio are out of scope.

## PDF in, PDF out

1. `pdf extract --in file.pdf --out <tmp>/source.md`. If `scanned_pages` is non-empty, tell the user those pages have no text layer (OCR needed, errors possible).
2. Run the normal workflow on the extracted text. Keep headings and lists as Markdown (`#`, `-`, `1.`, `|` tables).
3. `pdf build --in <tmp>/rewrite.md --out <user-chosen path or next to the original>/<name>.rewritten.pdf`. Never overwrite the original.
4. The build re-extracts the new PDF and compares it with the rewrite. `status: pass` → hand it over. `fail` → the file is renamed `*.FAILED.pdf`; don't hand it over; report the mismatch. `pass-visual-only` → fallback engine: say copy/paste of complex-script text may be imperfect. Exit 3 / `error` → run `doctor --files` and give the user the fix command.
5. The new PDF is a clean re-layout of the rewritten text (headings, lists, tables), not a pixel copy of the original design. Say so.

## Image in, image out (slides, screenshots, posters)

1. Look at the image yourself first. Then `image extract --in img.png --lang <xx> --out <tmp>/ocr.json`. It returns `lines` (each with `ids`, `text`, `box`).
2. **OCR misreads text, especially numbers** (2,500 → 250). Correct each line's text from your own reading of the image before rewriting. Lines in `low_confidence` need extra care.
3. Rewrite the lines with the normal workflow (analyze → rewrite → verify on the corrected text). Keep each rewrite about as long as the original; it is drawn in the original box.
4. Write `<tmp>/edits.json` as `[{"ids": [2, 3], "text": "new line"}, …]` (one entry per line you change; unchanged lines can be left out).
5. `image build --in img.png --lang <xx> --regions <tmp>/ocr.json --edits <tmp>/edits.json --out <name>.rewritten.png`. Never overwrite the original.
6. **Look at the `preview` (before/after) image yourself** before handing over. `status`:
   - `pass`: the new text was re-read by OCR.
   - `check-numbers`: text re-read fine but some numbers weren't (usually OCR limits). Confirm them visually.
   - `fail`: renamed `*.FAILED.png`. Don't hand it over; report why.
7. Works well on flat or simple backgrounds (slides, screenshots, posters). For stylized logos, handwriting, curved or photographed text, return the rewritten text only and say why.
