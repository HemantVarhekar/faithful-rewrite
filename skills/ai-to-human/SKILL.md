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
python -I scripts/aitoh.py doctor                     # environment check with fix commands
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
- Video and audio are out of scope. For PDFs and images: extract the text, run the normal workflow, and return text (file output arrives in a later version).
