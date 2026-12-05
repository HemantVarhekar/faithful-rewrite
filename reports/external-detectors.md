# External AI-detector check (synthetic text only)

Run 2026-12-05 in the built-in browser. **Only synthetic test text** was submitted (written for this test; no user data).
Sites needing an account, a CAPTCHA or acceptance of terms were skipped, as agreed.

Texts: [before](../evals/fixtures/external/en.before.txt) (154 words, AI-style) → [after](../evals/fixtures/external/en.after.txt) (106 words, rewritten with the ai-to-human workflow).

| Detector | Before | After | Notes |
|---|---|---|---|
| QuillBot AI Detector (model v7.1.0) | **100 %** AI-generated · 0 % human | **33 %** AI-generated · **67 %** human-written | No account needed |
| Sapling AI Detector | — | — | Skipped: Cloudflare "verify you are human" check (a CAPTCHA) |
| GPTZero | — | — | Skipped: the scan opens app.gptzero.me in a new tab (account flow) |

## Our own metrics on the same pair
| Metric | Before | After |
|---|---|---|
| ai-to-human score (threshold 3.0 for prose:en) | 10.6 (12 findings) → rewrite | **0.0** (0 findings) → keep |
| Meaning check | — | **REVIEW**: two modals changed ("must leverage" → "need … to make it work"; "can help" → "keep"); the claim check confirms both claims kept |

## What this does and doesn't show
- One detector, one sample: an anecdote, not a benchmark. The efficacy report (reports/efficacy.md) is the measured evidence.
- The skill's goal is clearer, more human writing with facts intact, **not** detector evasion (reference.md R§3: detectors are unreliable and biased against non-native writers). The detector result is shown only because it was requested as an external sanity check.
- **The meaning check caught an unfaithful first draft**: an earlier rewrite (kept as [en.after-unfaithful.txt](../evals/fixtures/external/en.after-unfaithful.txt)) invented "a short call every Monday", plus three claims with no source. Layer 1 failed it on "monday"; the claim check found the rest. That is the skill working as designed.
