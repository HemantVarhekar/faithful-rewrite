# Bulk sample results

Run over the local set in `samples/bulk/` (29,000 files: 28 categories in 3.0 min on 2026-12-08, images in 116 min on 2026-12-10). Rebuild the set with `python tools/make_bulk_samples.py`; rerun with `python tools/run_bulk_samples.py --images`.

Read this with the sources in mind: `*-hc3` are real ChatGPT answers, `human-prose-*` are real human text (Wikipedia, Tatoeba, HC3 human answers). Every other `ai-*`, plan, slide and code sample is generated from templates that share vocabulary with the rule packs, so those rates check that the pipeline works end to end; they are not real-world accuracy.

| Category | Files | Measures | Score | Type right | Language right | Notes |
|---|---|---|---|---|---|---|
| ai-prose-en-GB | 1000 | flagged for rewrite | **100.0%** | 100.0% | 94.8% |  |
| ai-prose-en-US | 1000 | flagged for rewrite | **100.0%** | 100.0% | 88.7% |  |
| ai-prose-en-hc3 | 1000 | flagged for rewrite | **67.5%** | 100.0% | 100.0% |  |
| ai-prose-es | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-fr | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-hi | 1000 | flagged for rewrite | **98.8%** | 100.0% | 100.0% |  |
| ai-prose-ja | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-mr | 1000 | flagged for rewrite | **97.0%** | 100.0% | 100.0% |  |
| ai-prose-pt | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-zh | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| ai-prose-zh-hc3 | 1000 | flagged for rewrite | **74.9%** | 100.0% | 95.7% |  |
| code-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% |  |  |
| code-human | 1000 | left alone (not flagged) | **96.0%** | 95.1% |  |  |
| human-prose-en | 1000 | left alone (not flagged) | **95.0%** | 100.0% | 99.9% |  |
| human-prose-es | 1000 | left alone (not flagged) | **98.0%** | 99.8% | 99.6% |  |
| human-prose-fr | 1000 | left alone (not flagged) | **97.6%** | 97.7% | 98.8% |  |
| human-prose-hi | 1000 | left alone (not flagged) | **98.0%** | 100.0% | 99.8% |  |
| human-prose-ja | 1000 | left alone (not flagged) | **94.1%** | 100.0% | 100.0% |  |
| human-prose-mr | 1000 | left alone (not flagged) | **97.5%** | 100.0% | 99.6% |  |
| human-prose-pt | 1000 | left alone (not flagged) | **96.8%** | 99.9% | 100.0% |  |
| human-prose-zh | 1000 | left alone (not flagged) | **95.3%** | 100.0% | 98.1% |  |
| image | 1000 | rewritten image passes the re-read check (pass or check-numbers) | **99.8%** |  |  | strict pass 58.8%; ocr line read 95.9%; ocr missed line 0.0%; by language: en 100.0%, es 100.0%, fr 100.0%, hi 100.0%, ja 100.0%, mr 100.0%, pt 100.0%, zh 98.4% |
| meaning-broken | 1000 | broken rewrite FAILs | **98.2%** |  |  | surfaced 100.0%; by trap: entity_drop 100.0%, modal_swap 100.0%, month_change 100.0%, negation_drop 87.5%, number_change 100.0%, number_drop 100.0%, url_change 100.0% |
| meaning-faithful | 1000 | faithful rewrite not FAILed | **100.0%** |  |  | clean pass 95.8% |
| pdf | 1000 | text read back matches the source | **100.0%** |  |  | numbers ok 100.0%; extracted text flagged 93.5%; by language: en 100.0%, es 100.0%, fr 100.0%, hi 100.0%, ja 100.0%, mr 100.0%, pt 100.0%, zh 100.0% |
| plan-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% | 91.0% |  |
| plan-human | 1000 | left alone (not flagged) | **94.3%** | 100.0% | 100.0% |  |
| slides-ai | 1000 | flagged for rewrite | **100.0%** | 100.0% | 100.0% |  |
| slides-human | 1000 | left alone (not flagged) | **100.0%** | 100.0% | 100.0% |  |

Images, read with care: this row is from the run before the 2026-12-10 fix. "check-numbers" means the drawn text passed but OCR did not read back every number; every Hindi and Marathi image landed there. In the images checked by eye (Hindi, Marathi, French, Chinese, Japanese) the picture was right and OCR had misread a symbol (₹ as २, 0 as O, a dropped 0). The check also missed one real defect: when a title wrapped onto two lines, the second line stayed in the image (`image/0005.png`, French). Both are fixed; on the first 48 images (6 per language) 43 now pass and 5 are check-numbers, 4 of them a Japanese "2つ" that OCR reads as "?つ". A full rerun replaces this row.
