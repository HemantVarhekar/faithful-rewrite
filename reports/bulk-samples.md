# Bulk sample results

Run on 2026-12-20 over the local set in `samples/bulk/` (39,000 files; the 1,000 images read from their 2026-12-10 to 2026-12-17 results, 3.3 min). Rebuild the set with `python tools/make_bulk_samples.py`; rerun with `python tools/run_bulk_samples.py --images`.

Read this with the sources in mind: `*-hc3` are real ChatGPT answers (early 2023), `*-coling-*` are real model output and matching human text from the COLING 2025 MGT set (GPT-4o, Llama-3-70B, Gemma-2-9B in English; GPT-3 and GPT-3.5 in Chinese), `human-prose-*` are real human text (Wikipedia, Tatoeba, HC3 human answers). Every other `ai-*`, plan, slide and code sample is generated from templates that share vocabulary with the rule packs, so those rates check that the pipeline works end to end; they are not real-world accuracy.

| Category | Files | Measures | Score | Type right | Language right | Notes |
|---|---|---|---|---|---|---|
| ai-prose-en-GB | 1000 | flagged for rewrite | **100.0%** | 100.0% | 94.8% |  |
| ai-prose-en-US | 1000 | flagged for rewrite | **100.0%** | 100.0% | 88.7% |  |
| ai-prose-en-coling-gemma2 | 1000 | flagged for rewrite | **53.0%** | 98.9% | 100.0% |  |
| ai-prose-en-coling-gpt4o | 1000 | flagged for rewrite | **71.0%** | 96.6% | 100.0% |  |
| ai-prose-en-coling-llama3 | 1000 | flagged for rewrite | **51.0%** | 99.7% | 99.9% |  |
| ai-prose-en-hc3 | 1000 | flagged for rewrite | **65.4%** | 100.0% | 100.0% |  |
| ai-prose-es | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-fr | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-hi | 1000 | flagged for rewrite | **98.8%** | 100.0% | 100.0% |  |
| ai-prose-ja | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-mr | 1000 | flagged for rewrite | **97.0%** | 100.0% | 100.0% |  |
| ai-prose-pt | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-zh | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-zh-coling-gpt3 | 1000 | flagged for rewrite | **48.0%** | 99.5% | 96.8% | by model: davinci 37.8%, gpt-3.5-turbo 54.7% |
| ai-prose-zh-hc3 | 1000 | flagged for rewrite | **73.9%** | 100.0% | 95.7% |  |
| code-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% |  |  |
| code-ai-java | 1000 | flagged for rewrite | **100.0%** | 100.0% |  |  |
| code-ai-js | 1000 | flagged for rewrite | **100.0%** | 100.0% |  |  |
| code-human | 1000 | left alone (not flagged) | **96.0%** | 95.1% |  |  |
| code-human-java | 1000 | left alone (not flagged) | **98.7%** | 100.0% |  |  |
| code-human-js | 1000 | left alone (not flagged) | **95.7%** | 98.8% |  |  |
| human-prose-en | 1000 | left alone (not flagged) | **94.3%** | 100.0% | 99.9% |  |
| human-prose-en-coling | 1000 | left alone (not flagged) | **92.3%** | 99.7% | 99.9% |  |
| human-prose-es | 1000 | left alone (not flagged) | **98.0%** | 99.8% | 99.6% |  |
| human-prose-fr | 1000 | left alone (not flagged) | **97.6%** | 97.7% | 98.8% |  |
| human-prose-hi | 1000 | left alone (not flagged) | **98.0%** | 100.0% | 99.8% |  |
| human-prose-ja | 1000 | left alone (not flagged) | **94.1%** | 100.0% | 100.0% |  |
| human-prose-mr | 1000 | left alone (not flagged) | **97.5%** | 100.0% | 99.6% |  |
| human-prose-pt | 1000 | left alone (not flagged) | **96.8%** | 99.9% | 100.0% |  |
| human-prose-zh | 1000 | left alone (not flagged) | **94.4%** | 100.0% | 98.1% |  |
| human-prose-zh-coling | 1000 | left alone (not flagged) | **95.5%** | 99.9% | 97.4% |  |
| image | 1000 | rewritten image passes the re-read check (pass or check-numbers) | **100.0%** |  |  | strict pass 95.1%; ocr line read 95.9%; ocr missed line 0.0%; error 0.0%; by language: en 100.0%, es 100.0%, fr 100.0%, hi 100.0%, ja 100.0%, mr 100.0%, pt 100.0%, zh 100.0% |
| meaning-broken | 1000 | broken rewrite FAILs | **98.2%** |  |  | surfaced 100.0%; by trap: entity_drop 100.0%, modal_swap 100.0%, month_change 100.0%, negation_drop 87.5%, number_change 100.0%, number_drop 100.0%, url_change 100.0% |
| meaning-faithful | 1000 | faithful rewrite not FAILed | **100.0%** |  |  | clean pass 95.8% |
| pdf | 1000 | text read back matches the source | **100.0%** |  |  | numbers ok 100.0%; extracted text flagged 93.5%; by language: en 100.0%, es 100.0%, fr 100.0%, hi 100.0%, ja 100.0%, mr 100.0%, pt 100.0%, zh 100.0% |
| plan-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% | 91.0% |  |
| plan-human | 1000 | left alone (not flagged) | **94.3%** | 100.0% | 100.0% |  |
| slides-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| slides-human | 1000 | left alone (not flagged) | **100.0%** | 100.0% | 100.0% |  |

Images, read with care: "check-numbers" means the new text was drawn but OCR did not read back every number, so the preview should be looked at. All 49 left are Japanese slides where OCR reads the 2 in "まず2つ" as "?" or "ろ"; the tool does not guess a digit it did not see. Before the 2026-12-10 fixes, strict pass was 58.8%: OCR misreads (₹ read as २, ३ or र; a thousands comma read as a space or a period; O for 0) flagged correct images, and one real defect slipped through, the second line of a wrapped title left in the image (`image/0005.png`, French). Both are fixed. The first 722 images of this row ran on the code from commit `4e66b63`; the rest, and every Chinese, Hindi and Marathi image that was rerun after the number-check fixes, ran on the later code with the weight and size fixes. Those change how text looks, not what the check measures.

Code, read with care: Java and JavaScript were added on 2026-12-17. The AI-style samples are generated from templates (like the Python ones), so 100% shows the rules fire, not real-world accuracy. The human samples are real: 1,000 methods from the JDK 21 class library (java.base) and 1,000 functions from 208 hand-written npm packages (compiled and minified files skipped, at most 30 per package). Before the fixes that day, 23.6% of the human Java and 20.9% of the human JavaScript were flagged, almost all by the comment-ratio rule counting Javadoc and JSDoc blocks; a third of the Java methods were also read as prose.

Real model output, read with care: the six `*-coling-*` sets were added on 2026-12-20, 1,000 texts each, sampled from the dev split of the COLING 2025 MGT set (Apache-2.0). The English AI texts are GPT-4o, Llama-3-70B and Gemma-2-9B answering WikiHow, Reddit, arXiv, Wikipedia, PeerRead and essay tasks; the human text is from the same tasks. The Chinese AI texts are GPT-3 (davinci) and GPT-3.5 Baike/Web QA answers. Before that day's change, the newer English models were flagged 49.0% (GPT-4o), 41.2% (Llama-3-70B) and 38.4% (Gemma-2-9B), with 93.7% of the matching human text left alone. The change is one mined phrase list, `en.mined-coling.json`, built only from the train split (no shared rows). Part of what is still missed was written to imitate a style (a child's voice, WikiHow's step format), which a quality check has no reason to flag. A Chinese list mined the same way caught fragments of everyday phrasing (果您 from 如果您) and was not kept.

Scoring change, 2026-12-20: overlapping word-list hits now count once (one stock phrase had been matched by four lists and scored four times). Thresholds were recalibrated (only Chinese moved, 2.88 to 2.73). Effect on this table: GPT-4o 72.4% to 71.0%, Llama-3-70B 52.6% to 51.0%, Gemma-2-9B 54.4% to 53.0%, HC3 English 68.9% to 65.4%, human English left alone 93.9% to 94.3%; 29 of 39 sets unchanged.
