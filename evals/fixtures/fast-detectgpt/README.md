# Fast-DetectGPT pairs

`pairs.jsonl` holds 24 drafts and their rewrites. Each draft is roughly the first 170 words of a text from the dev split of the
COLING 2025 MGT set ([Jinyan1/COLING_2025_MGT_multingual](https://huggingface.co/datasets/Jinyan1/COLING_2025_MGT_multingual),
Apache-2.0): 8 each by GPT-4o, Llama-3-70B and Gemma-2-9B, all flagged by the analyzer. Each rewrite was written by Claude
following this skill on 2026-12-20, with the skill's two repair loops on the meaning check.

Every row keeps the analyzer score before and after and the final meaning-check verdict with its open issues. The facts in the
drafts are the models' own and were not checked against the world; the rewrites keep them as written.

Scores: `python tools/fast_detectgpt.py` (see `reports/fast-detectgpt.md`).
