# Outside check: Fast-DetectGPT

Run on 2026-12-20 on a laptop CPU (Intel Core i3-1005G1, no GPU) with `python tools/fast_detectgpt.py`.

**What it is.** [Fast-DetectGPT](https://arxiv.org/abs/2310.05130) (Bao et al., ICLR 2024) is a zero-shot detector: it asks how much
more predictable a text is than what a language model would write in its place. It is not part of the skill and was not trained or
tuned on any of our data. Scoring model: EleutherAI/gpt-neo-1.3B (MIT), first 256 tokens of each text, white-box setting (the same
model samples and scores). The paper's default is gpt-neo-2.7B; on this CPU that would have taken more than 5 hours, so the smaller
model was used.

**Threshold.** Set on human text only: the 95th percentile of 120 human texts from the COLING 2025 MGT dev split (WikiHow, Reddit,
arXiv, Wikipedia, PeerRead and essay tasks), so 5% of that human text is judged AI.

**Sets.** 120 texts each from GPT-4o, Llama-3-70B and Gemma-2-9B (same dev split and tasks), plus 24 drafts and their rewrites.
The drafts are the first ~170 words of 24 other texts by the same three models (8 each, WikiHow left out), all flagged by the
skill's analyzer. Claude rewrote each one following the skill, with the skill's two repair loops. Pairs, checks and scores:
[evals/fixtures/fast-detectgpt/](../evals/fixtures/fast-detectgpt/).

Threshold: 1.718 (95th percentile of `human-en-coling`, so 5% of that human text is flagged).

| Set | Texts | Judged AI | Judged human | AUC vs human |
|---|---|---|---|---|
| ai-gemma2-9b | 120 | 70.8% | 29.2% | 0.909 |
| ai-gpt4o | 120 | 69.2% | 30.8% | 0.943 |
| ai-llama3-70b | 120 | 75.8% | 24.2% | 0.875 |
| draft (AI) | 24 | 87.5% | 12.5% | 0.965 |
| human-en-coling | 120 | 4.2% | 95.8% |  |
| rewrite (skill) | 24 | 29.2% | 70.8% | 0.840 |

Same 24 texts before and after the rewrite: score fell for 24; 14 went from judged AI to judged human; mean score 3.12 -> 1.38.

## Reading it

- Rewriting lowered the Fast-DetectGPT score of every one of the 24 drafts (mean 3.12 to 1.38). At the 5% threshold, 70.8% of the
  rewrites are judged human, against 12.5% of the same drafts before. The target was 95%; this does not reach it.
- The result depends on the threshold. At a 10% human false-flag threshold (1.26) only 41.7% of rewrites are judged human; at 1%
  (1.98) it stays at 70.8%. The rewrites sit close to the human range, not inside it.
- By model, drafts judged AI before / rewrites judged AI after: GPT-4o 5/8 to 3/8, Llama-3-70B 8/8 to 2/8, Gemma-2-9B 8/8 to 2/8.
- After the skill's checks, 0 of the 24 rewrites were still flagged by the skill's own analyzer, and the meaning check gave 18 PASS,
  4 REVIEW and 2 FAIL. The two FAILs are left open on purpose: a typo in the source ("Fortunais") and dropped "not only … but also"
  framing, which the writing rules remove.
- For comparison, Fast-DetectGPT itself catches 69-76% of the three models' text at this threshold (AUC 0.875-0.943), a little more
  than the skill's phrase-based analyzer (52.6-72.4% at 8.0% human false flags). They are built for different jobs: the analyzer
  points at what to fix, Fast-DetectGPT gives one number.

## Limits

- 24 rewrites is a small sample, and Claude wrote them. Claude's own writing habits, shaped by the same rules, are part of the result.
- English only. Fast-DetectGPT and its scoring models are built mainly for English; scores for the other seven languages would be
  much less reliable, so none are reported.
- One detector with a 1.3B scoring model on 256 tokens. Commercial detectors (GPTZero, Originality.ai and others) were not tested.
- The goal of the skill is clearer writing with the facts intact, not passing detectors. This check is an outside second opinion on
  whether rewrites move away from typical model output.
