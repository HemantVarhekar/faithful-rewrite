# Plan: **ai-to-human**, a Claude skill and plugin

> Sources: every claim below points to a section of [reference.md](reference.md), written as **[R§n]**.
> Claims with no source there are labeled **(unsourced heuristic)**.
> **How it's built** (system architecture, Python vs Rust, design patterns, optimization, contracts): see **[architecture.md](architecture.md)**.
> Status: **v0.1 built overnight 2026-12-05** (plus PDF and image output). Build log and measured results: **[steps.md](steps.md)**.

### Citation key: [reference.md](reference.md)
| Key | Section in reference.md |
|---|---|
| **R§1** | [Prose: signs of AI writing](reference.md#1-prose-signs-of-ai-writing-strongest-evidence) |
| **R§2** | [Statistical detectors](reference.md#2-statistical-detectors-how-they-work) |
| **R§3** | [Why detectors fail](reference.md#3-why-detectors-fail-the-basis-for-the-skills-ethics) |
| **R§4** | [Existing public skills and tools](reference.md#4-existing-public-skills-and-tools-competitors-and-things-to-learn-from) |
| **R§5** | [Code](reference.md#5-code-research-exists-but-no-practical-checklist) |
| **R§6** | [Slides](reference.md#6-slides-weak-evidence-blogs-only) |
| **R§7** | [Plans](reference.md#7-plans-weakest-evidence-blogs-only) |
| **R§8** | [Detecting AI text in other languages](reference.md#8-detecting-ai-text-in-other-languages) |
| **R§9** | [Non-English AI tells](reference.md#9-non-english-ai-tells) |
| **R§10** | [Language resources](reference.md#10-language-resources-scope-top-100--indian-languages) |
| **R§11** | [Checking that a rewrite kept the meaning](reference.md#11-checking-that-a-rewrite-kept-the-meaning) |
| **R§12** | [Output files: PDF and image](reference.md#12-output-files-pdf-and-image-and-why-videoaudio-is-out-of-scope) |
| — | [To verify before citing](reference.md#to-verify-before-citing) |

---

## 1. Why this skill, and why not another "humanizer"

Prose humanizers already exist. **blader/humanizer** and **stop-slop** rewrite English prose using Wikipedia's "Signs of AI writing" [R§1, R§4].
This skill covers the five gaps they leave:

| # | Gap | Why it's a gap today |
|---|---|---|
| G1 | **Code** | Research exists but there is no practical checklist, and no skill does it [R§5] |
| G2 | **Slides** | Evidence is only in blogs; no skill does it [R§6] |
| G3 | **Plans** | Evidence is only in blogs; no skill does it [R§7] |
| G4 | **Non-English** | Almost every de-slop guide covers English only [R§9] |
| G5 | **Meaning check** | Existing skills rewrite but never verify that facts survived |

**Positioning:** *"Make it read like a careful human made it, and prove that nothing important changed."*
It improves quality. It is **not** a tool for getting past AI detectors, because detectors are unreliable and biased against non-native writers [R§3].

---

## 2. The complete workflow: what happens on every request

```mermaid
flowchart TD
    A[User input: text / code / slides / plan + optional goal & audience] --> B[1. Intake]
    B --> C[2. Classify content type]
    C --> D[3. Detect language, script, romanization]
    D --> D2{Confidence low?}
    D2 -- Yes --> D3[Ask user to confirm language]
    D2 -- No --> E
    D3 --> E[4. Load the right references]
    E --> F[5. Diagnose: detect_tells.py + Claude review]
    F --> G{6. Score above threshold or any high-severity flag?}
    G -- No --> R[Report: 'already reads human' + why]
    G -- Yes --> H[7. Protect: extract facts that must not change]
    H --> I[8. Rewrite]
    I --> J[9. Meaning check, three layers]
    J -- FAIL --> K[Repair the rewrite, max 2 loops]
    K --> J
    J -- PASS / REVIEW --> L[10. Report: rewrite + change log + verdict + language tier]
    L --> O{PDF or image input, or file requested?}
    O -- Yes --> P[11. Build PDF / edited image → re-extract & verify → download]
    O -- No --> Q[Done]
    J -- still FAIL after 2 loops --> M[Return best rewrite + flagged diffs for the user to decide]
```

### Step by step

| Step | What happens | Tool or file |
|---|---|---|
| **1. Intake** | Accept pasted text, a file path (.md, .txt, .docx, .pptx, source code, **.pdf**, **.png/.jpg/.webp**) or a selection. For a PDF or image, the text is extracted first (see G6), and the rest of the workflow runs on that text. Ask for **audience and purpose only if they are missing and it matters**, for example a plan with no stated reader. | SKILL.md |
| **2. Classify type** | `prose`, `code`, `slides` or `plan`. Use the file extension first, then structure (tasks, owners or dates → plan; slide separators → slides). Mixed input is split into segments, each with its own type. | `detect_tells.py --type auto` |
| **3. Detect language** | (a) **Script** from Unicode ranges (standard library). (b) **Language within the script** from frequent-word profiles; Devanagari alone covers Hindi, Marathi, Nepali, Sanskrit, Maithili, Bodo, Dogri, Konkani and Bhojpuri. (c) **Romanized Indic** (Hinglish and others written in Latin script), detected from frequent romanized function words (*hai, nahi, kya, aur*) and checked against the romanized CC-100 corpora [R§10]. (d) **Code-mixing** per sentence. The result includes a **confidence**. If confidence is low, the skill **asks the user** rather than guessing. Optional: GlotLID. | `scriptinfo.py` |
| **4. Load references** | Load only what this request needs: the content-type file, plus `languages/_generic.md`, plus the language file if one exists (tier A `.md` or tier B `.json`). | `references/*` |
| **5. Diagnose** | The script gives the same flags on every run, then Claude adds judgment (tone, inflated claims, invented content). Each finding shows the line, the pattern and its severity. | `detect_tells.py` → JSON |
| **6. Decide** | **Score** = severity-weighted flags (high 3, medium 2, low 1) per 100 words, or per 250 characters for languages written without spaces. Rewrite if score ≥ **threshold** *or* there is any high-severity flag. The threshold is **calibrated in Phase 2** so that ≤10% of the human-written fixtures (including non-native English and Hinglish) would be rewritten. Until then, the default is 3.0 (provisional). | `detect_tells.py` |
| **7. Protect** | Extract the **protected items**: numbers (native digits normalized), dates, money, percentages, names, URLs, code identifiers, quoted text, negations (where the language allows; see G5) and modal verbs. | `check_meaning.py --extract` |
| **8. Rewrite** | Apply the rules for the content type and language. Keep the author's voice, register and **code-mixing**. **Never invent facts, owners, dates or metrics.** Missing specifics become `[TODO: …]` placeholders or questions to the user. Code: change comments and docstrings only, unless the user asks for more. | references + Claude |
| **9. Meaning check** | Three layers (§3 G5). `[TODO: …]` placeholders and questions are **exempt** from the "added claim" rule. | `check_meaning.py` |
| **10. Report** | The rewrite, a **change log** grouped by pattern, the **meaning-check verdict**, the **language and tier** (with confidence), and open questions. | SKILL.md template |
| **11. Output file** *(when the input was a PDF or image, or the user asks for one)* | Build the **downloadable file**: a new PDF, or the edited image plus a before/after preview. Then **verify it**: re-extract the text from the output (PDF text layer or OCR) and confirm it matches the approved rewrite, which catches broken script shaping and dropped lines. | `make_pdf.py` / `edit_image.py` |

### Output template (what the user sees)
```
## Rewrite
<rewritten content>

## What changed (7 edits)
- Removed stock openers (2): "In today's fast-paced world…"
- Varied sentence rhythm (3 paragraphs)
- Replaced vague claims with the specifics already in the source (2)

## Meaning check: PASS
- Protected facts: 14/14 kept (numbers, dates, names, negations)
- Claims: 9 in original → 9 in rewrite, none added, none weakened (2 TODO placeholders exempt)
- [optional] Similarity 0.93, entailment both directions ✓

## Language: Hindi, Devanagari (tier A, curated), confidence high
## Open questions: Who owns task 3? What is the launch date?
```

---

## 3. How each gap is closed, with references

### G1: Code
**References:** Whodunit, multilingual code stylometry, which-LLM-wrote-your-code, self-admitted AI code on GitHub, inaccurate LLM comments, DEV and Level Up checklists, and the counterpoint that the tells are fading [R§5]. Detectors on code are unreliable [R§3, DZone].

| Pattern | Source | Fix |
|---|---|---|
| Comments that narrate the code (`# create an empty list`) | [R§5] DEV, Level Up | Delete, or explain *why* |
| Comments crediting the AI (`# Generated by ChatGPT`) | [R§5] arXiv 2406.19544 | Remove, and flag it to the user |
| Hedging TODOs (`# might need to adjust this later`) | [R§5] DEV 1k-star scan | Turn into a concrete TODO, or remove |
| Numbered step comments (`# Step 1 … Step 2`) | [R§5] DEV 1k-star scan | Remove, or split into well-named functions |
| Boilerplate docstrings that repeat the type hints | (unsourced heuristic) | Keep only if they add meaning |
| More blank lines and helper functions than a human would write | [R§5] Whodunit | **Flag only** |
| Too much defensive code (`except Exception: pass`) | (unsourced heuristic) | **Flag only**, since changing it changes behavior |
| Generic names (`data`, `result`, `process_data`) | (unsourced heuristic) | Suggest names; rename only with consent |
| Comment and code disagree | [R§5] arXiv 2406.14836 | **Flag as a bug** |

**Safety:** behavior must not change. Python output must still pass `ast.parse`. For other languages the user's tests are the check. The diff must touch only comments and docstrings unless the user approved more.

### G2: Slides
**References:** DEV, Plus AI, the Everyday AI comparison, Prezi [R§6]. The evidence is weak, so these rules are **quality rules**, not detection claims.

| Pattern | Source | Fix |
|---|---|---|
| Gradient title slide with oversized text | [R§6] DEV | Plain title |
| Bullet walls with no hierarchy | [R§6] DEV | Fewer bullets; a visual where the content supports one |
| Invented storyline or filler slides | [R§6] Everyday AI | Flag slides with no source in the input; ask before keeping them |
| Topic-label headlines ("Market Overview") | (unsourced heuristic) | Claim headline **only if the claim is already on that slide**; otherwise ask the user. Never invent the claim. |
| The same "Overview → Benefits → Challenges → Conclusion" arc | (unsourced heuristic) | Suggest the arc the content needs |
| Generic closing ("Thank you! Questions?") | (unsourced heuristic) | End on the decision or next step, if the input states one |

**Input formats:** .pptx (read and write through the existing `pptx` skill), Markdown or Marp outlines, pasted slide text.

### G3: Plans
**References:** Thoughtbot, Toptal, UCD, MPUG, ProjectManager, ProductPlan, Digital PM handbook [R§7].

| Pattern | Source | Fix |
|---|---|---|
| Tasks that could run in parallel, listed in sequence | [R§7] Toptal | Show the real dependencies and what can run in parallel |
| Generic actions | [R§7] UCD | Pull specifics from the user's context, or ask |
| Same template as every competitor | [R§7] Thoughtbot | Cut boilerplate sections |
| No owners, dates or dependencies | (unsourced heuristic) | `[TODO: owner]` + ask the user, never invent |
| Generic risks ("scope creep") | (unsourced heuristic) | Ask for project-specific risks |
| Placeholder metrics ("improve efficiency") | (unsourced heuristic) | Ask for a target and a baseline |
| Phases that are all the same length | (unsourced heuristic) | Flag; ask for real estimates |

### G4: Non-English (world top 100 + all 22 scheduled Indian languages)
**References:** M4GT-Bench, MULTITuDE, CT² (Hindi), IndicDetect, TRIDENT/SHAKTI [R§8]; the Chinese AI味 sources [R§9]; Ethnologue 2026 via Wikipedia, CC-100, AI4Bharat IndicTrans2 [R§10]; slop-forensics and Antislop for building lists from data [R§4].

**The key finding to reuse:** AI text in other languages often has an **"English skeleton"**: native words on English sentence structure, rhythm and connectors [R§9, Yage]. This check works in every language, so even tier C gets real value.

#### Quality tiers (shown to the user on every run)
| Tier | How it's built | Trust level | Initial languages |
|---|---|---|---|
| **A, curated** | Rules written **in our own words** from published research + reviewed by a native speaker | High | English, Hindi, Chinese (Mandarin) |
| **B, data-driven** | `build_phrase_list.py` (slop-forensics method): LLM output vs a **human corpus** (CC-100, IndicCorp v2, Wikipedia), ranked by how much more often the LLM uses each phrase | Medium (needs native review to reach A) | Every language in the scope below **that has a human corpus** |
| **C, generic** | Structural rules for any language + the English-skeleton check + Claude's knowledge of the language | Basic | Everything else, including languages without a corpus |

#### Rules for every language (`languages/_generic.md`)
- Sentence-length variance: every sentence about the same length is a tell [R§9 CSSN; R§4 dslop]
- Stacked connectors (the local equivalents of "Firstly / Moreover / In conclusion") [R§9 CSSN]
- Closing summaries that restate the paragraph ("This highlights the importance of…") [R§1, R§9 CSSN]
- Punctuation that doesn't belong to the language (em-dash chains, English-style quotation marks) [R§9 Claude Code HQ; R§4 dslop]
- **English skeleton:** calqued idioms, English word order, passive constructions the language avoids [R§9 Yage]
- Lists that always come in threes (unsourced heuristic)
- Register mismatch: overly formal or Sanskritized vocabulary where everyday writing uses common or borrowed words (unsourced heuristic)
- **Code-mixing and romanization are kept as written.** Hinglish and Tanglish are natural human writing; never "purify" them.

#### Language scope

**India: all 22 scheduled languages (Eighth Schedule) + English**

| Language | Script | CC-100 corpus? | Start tier |
|---|---|---|---|
| Hindi | Devanagari (+ romanized) | ✓ (+ hi_rom) | **A** |
| Bengali | Bengali-Assamese (+ romanized) | ✓ (+ bn_rom) | B |
| Telugu | Telugu (+ romanized) | ✓ (+ te_rom) | B |
| Tamil | Tamil (+ romanized) | ✓ (+ ta_rom) | B |
| Urdu | Perso-Arabic (+ romanized) | ✓ (+ ur_rom) | B |
| Marathi, Gujarati, Kannada, Malayalam, Punjabi (Gurmukhi/Shahmukhi), Odia, Nepali, Sanskrit, Sindhi, Assamese | own scripts | ✓ | B |
| Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri (Meitei Mayek), Santali (Ol Chiki) | various | **✗ not in CC-100** | **C**, until a corpus is found (IndicCorp v2 may cover some; to verify) |

Large non-scheduled languages (Bhojpuri, Rajasthani, Tulu, Bhili, Gondi and others) start at **tier C**. Bhojpuri is also in the world top 38 and is a candidate for an early tier-B corpus.
*The census figure (121 languages, about 19,500 mother tongues) is still in ["To verify" in reference.md](reference.md#to-verify-before-citing).*

**World: top 100.** This is built in two parts, because no free source ranks languages below 50M speakers.

*Part 1, ranks 1–38: by total speakers.* All languages with **50M+ total speakers**, from the **Ethnologue 2026** table on Wikipedia [R§10]:

| # | Language | M | # | Language | M | # | Language | M |
|---|---|---|---|---|---|---|---|---|
| 1 | English | 1,493 | 14 | Nigerian Pidgin | 121 | 27 | Persian (Iranian) | 82 |
| 2 | Mandarin Chinese | 1,183 | 15 | Egyptian Arabic | 118 | 28 | Korean | 82 |
| 3 | Hindi | 611 | 16 | Marathi | 99 | 29 | Amharic | 78 |
| 4 | **Spanish** | 561 | 17 | Vietnamese | 97 | 30 | Thai | 71 |
| 5 | Arabic (MSA) | 335 | 18 | Telugu | 96 | 31 | Javanese | 69 |
| 6 | **French** | 334 | 19 | Swahili | 95 | 32 | Italian | 66 |
| 7 | Bengali | 274 | 20 | Hausa | 94 | 33 | Gujarati | 62 |
| 8 | Portuguese | 269 | 21 | Turkish | 94 | 34 | Kannada | 59 |
| 9 | Indonesian | 255 | 22 | Western Punjabi | 90 | 35 | Levantine Arabic | 58 |
| 10 | Urdu | 246 | 23 | Tagalog | 87 | 36 | Sudanese Arabic | 54 |
| 11 | Russian | 210 | 24 | Tamil | 86 | 37 | Yoruba | 53 |
| 12 | German | 133 | 25 | Cantonese (Yue) | 86 | 38 | Bhojpuri | 53 |
| 13 | Japanese | 126 | 26 | Wu Chinese | 83 | | | |

Arabic dialects (Egyptian, Levantine, Sudanese) share MSA's rules plus a dialect-word list. Wu Chinese is mostly spoken, so it is handled with Mandarin rules plus a flag. Nigerian Pidgin has no CC-100 corpus, so it starts at tier C.

*Part 2, ranks 39–100: free proxy, ordered by human-text corpus size.* The languages that are **not already in part 1 or the Indian list**, ordered by their **CC-100 corpus size** [R§10]. Corpus size is what tier B needs to work. **This is not a speaker ranking.** Romanized and script variants are merged into their language; Latin and Esperanto are excluded because they have no native-speaker community.

| # | Language | CC-100 | # | Language | CC-100 | # | Language | CC-100 |
|---|---|---|---|---|---|---|---|---|
| 39 | Swedish | 21G | 60 | Serbian | 1.5G | 81 | Kurdish | 90M |
| 40 | Romanian | 16G | 61 | Azerbaijani | 1.3G | 82 | Somali | 78M |
| 41 | Finnish | 15G | 62 | Albanian | 1.3G | 83 | Lao | 63M |
| 42 | Hungarian | 15G | 63 | Georgian | 1.1G | 84 | Yiddish | 51M |
| 43 | Ukrainian | 14G | 64 | Kazakh | 889M | 85 | Uyghur | 46M |
| 44 | Norwegian | 13G | 65 | Icelandic | 779M | 86 | Frisian | 38M |
| 45 | Danish | 12G | 66 | Armenian | 776M | 87 | Malagasy | 29M |
| 46 | Polish | 12G | 67 | Galician | 708M | 88 | Xhosa | 25M |
| 47 | Bulgarian | 9.3G | 68 | Macedonian | 706M | 89 | Bosnian | 18M |
| 48 | **Dutch** | 7.9G | 69 | Belarusian | 692M | 90 | Sundanese | 15M |
| 49 | Greek | 7.4G | 70 | Basque | 488M | 91 | Oromo | 11M |
| 50 | Slovak | 6.1G | 71 | Sinhala | 452M | 92 | Haitian Creole | 9.1M |
| 51 | Hebrew | 6.1G | 72 | Mongolian | 397M | 93 | Tswana | 8.0M |
| 52 | Croatian | 5.7G | 73 | Afrikaans | 305M | 94 | Ganda | 7.3M |
| 53 | Czech | 4.4G | 74 | Burmese | 224M¹ | 95 | Igbo | 6.6M |
| 54 | Lithuanian | 3.4G | 75 | Welsh | 179M | 96 | Zulu | 4.3M |
| 55 | Slovenian | 2.8G | 76 | Kyrgyz | 173M | 97 | Wolof | 3.6M |
| 56 | Catalan | 2.4G | 77 | Uzbek | 155M | 98 | Fula (Fulah) | 3.1M² |
| 57 | Malay | 2.1G | 78 | Khmer | 153M | 99 | Lingala | 2.3M² |
| 58 | Latvian | 2.1G | 79 | Irish | 108M | 100 | Quechua | 1.5M² |
| 59 | Estonian | 1.7G | 80 | Pashto | 107M | | | |

¹ Burmese = Unicode (46M) + Zawgyi encoding (178M). The script detector must handle **Zawgyi** as well as Unicode Burmese.

² **Speaker-weighted override (your decision, rev. 3).** Web corpus size favors small, well-connected European languages over large African and South American ones. So **Breton, Romansh and Scottish Gaelic were swapped out** (they keep tier C), and **Fula, Lingala and Quechua were swapped in**, since each has millions of speakers. Limburgish, Northern Sotho and Guarani have comparable CC-100 sizes but stay outside the 100. The three added languages have the **smallest corpora in the list**, so their tier-B lists will be the least reliable and are built last.

**Combined coverage:** 38 + 62 + 22 Indian − 8 overlap (Hindi, Bengali, Urdu, Marathi, Telugu, Tamil, Gujarati, Kannada) = **114 languages**. *(Implementation note: Punjabi appears twice, as `pnb` Western Punjabi in Shahmukhi in the world list and `pa` in Gurmukhi in the Indian list, so it is not an overlap. The registry has 114 languages + en-US/en-GB = 116 entries.)* in scope. About 100 have a CC-100 corpus (eligible for tier B), and the rest start at tier C.

#### What the scripts must handle
- **Scripts:** Latin, Han (Simplified + Traditional), Kana, Hangul, Arabic/Perso-Arabic, Hebrew, Cyrillic, Greek, Armenian, Georgian, Ethiopic, Thai, Lao, Khmer, Myanmar (Unicode + **Zawgyi**), Sinhala, Mongolian (Cyrillic), Devanagari, Bengali-Assamese, Gurmukhi, Gujarati, Odia, Tamil, Telugu, Kannada, Malayalam, Ol Chiki, Meitei Mayek
- **Native digits:** normalized with `unicodedata.digit()`, so a changed number is caught in any script (Devanagari ०-९, Bengali ০-৯, Arabic-Indic ٠-٩, Persian ۰-۹, Tamil ௦-௯, Thai ๐-๙, Khmer, Lao, Myanmar…)
- **Sentence splitting** without English rules: । ॥ ۔ 。！？ ። ။ ។ and others
- **Languages without spaces** (Chinese, Japanese, Thai, Lao, Khmer, Burmese): scores are computed per character, not per word
- **Right-to-left** text (Arabic, Persian, Urdu, Hebrew, Yiddish, Pashto, Sindhi, Uyghur, Kurdish-Sorani): line and column positions in reports refer to the logical character order

### G5: Meaning check
**References:** AlignScore, Babakov et al.'s NLI content-preservation method, LaBSE, mDeBERTa-xnli (both variants), the BERTScore-factuality caveat [R§11].

| Layer | Runs | What it catches | How |
|---|---|---|---|
| **1. Protected facts** | Always, standard library only | Changed or lost numbers, dates, money, %, URLs, code identifiers, quoted text, names, modal verbs, and **negations where the language has separate negation words** | Extract from both versions → compare as multisets → PASS/FAIL with a diff |
| **2. Claims** | Always (Claude) | Dropped, added, weakened or strengthened claims | Claude lists the atomic claims and matches them. An added claim is a FAIL; `[TODO]` placeholders and questions are exempt. **This is the main negation check for languages that mark negation inside the verb.** |
| **3. Semantic** | Optional `--deep` (`pip install sentence-transformers transformers`) | Subtle drift in meaning | LaBSE cosine similarity per aligned sentence (109 languages) + mDeBERTa-xnli NLI in both directions (Babakov). Thresholds tuned on the eval set |

**How negation is checked, by language:** `_index.json` marks each language `negation: "lexical"` or `"morphological"`.
- **Lexical:** the language has separate negation words (English *not*, Hindi नहीं/न/मत, Spanish *no*, French *ne…pas*, Chinese 不/没). Layer 1 checks the word counts.
- **Morphological:** negation is a verb suffix or inflection (Tamil, Telugu, Kannada, Malayalam, Turkish, Japanese, Korean, Finnish, Hungarian and others). Layer 1 skips negation and the report says so, and layers 2 and 3 carry the check.

**Verdicts:** `PASS` (all layers clean) · `REVIEW` (only layer-3 soft warnings) · `FAIL` (any layer-1 loss, or an added or dropped claim) → repair, at most twice, then the user decides.
**Why not BERTScore:** it correlates poorly with factual accuracy [R§11, arXiv 2411.19203].

### G6: Output files: PDF and image (CPU only, no GPU needed)
**References:** [R§12]. Everything here runs on an ordinary laptop CPU.

#### PDF → rewritten text + a new PDF to download
| Mode | What you get | Difficulty | How |
|---|---|---|---|
| **A. Clean PDF** (default) | A new, well-formatted PDF with the rewritten text, headings and lists kept, and images from the original carried over | Easy | Extract the text and structure (pypdf / PyMuPDF) → rewrite → HTML → **WeasyPrint** → PDF |
| **B. Same layout** (opt-in, best effort) | The original PDF with the text replaced in place | Hard | PyMuPDF: redact the old text span → insert the new text in the same box, shrinking the font to fit. Pages where the text doesn't fit are **reported, not silently squeezed** |

- **Why WeasyPrint and not reportlab:** reportlab doesn't shape complex scripts, so Devanagari conjuncts, Tamil, Arabic and other scripts render broken. WeasyPrint shapes text with HarfBuzz.
- **Fonts:** Noto fonts are chosen per script from `_index.json`, which covers every script in G4, including Ol Chiki and Meitei Mayek.
- **Scanned PDFs** (no text layer): the pages are OCR'd first, and the report warns that OCR errors are possible.
- **Anthropic's `pdf` skill** [R§12] can be **called** for reading and form-filling when it's installed. Its code is not copied, because its license is listed as proprietary.
- **Verification:** extract the text from the new PDF → compare it with the approved rewrite (layer 1 of the meaning check). A mismatch means a font or shaping problem, so the file is FAILED and not handed over.

#### Image → rewritten text + an edited image to download
**Pipeline (all local, CPU):**
1. **Read:** Claude reads the image (vision) to understand the text and its context.
2. **Locate:** OCR (**Tesseract** by default; **PaddleOCR** optional) finds the bounding box of each text line. Claude's reading and the OCR result are merged, and if they disagree, Claude's reading wins for the content and the OCR box for the position.
3. **Rewrite:** the normal workflow (steps 2–9) runs on the extracted text.
4. **Erase:** build a mask from the text boxes. On flat backgrounds, fill with the sampled background color. On textured backgrounds, use **OpenCV inpainting** (Telea).
5. **Draw:** Pillow with the **RAQM** layout engine (needed for correct Indic and Arabic shaping) and a Noto font for the script. The text color is sampled from the original. The size is fitted to the box, with wrapping when the rewrite is longer.
6. **Verify:** OCR the output image → compare with the approved rewrite. Return the **edited PNG + a side-by-side before/after preview + the rewritten text**.

**Works well on:** slides, screenshots, posters, infographics and memes with plain text.
**Doesn't work well on:** stylized or handwritten text, text on curved or photographed surfaces, and text over faces or busy photos. These are **flagged** and the skill returns the rewritten text only.
**Optional AI mode (off by default):** an external image-edit API gives better visual matching, but costs money and **sends your image to a third party**. It's used only if you configure a key and agree on each run.

#### Out of scope: video and audio
These are **not planned**. Re-voicing and lip-sync need a large GPU, and putting new words in a real person's voice raises consent and deepfake concerns [R§12]. Users who need it are pointed to existing tools in [reference.md §12](reference.md#12-output-files-pdf-and-image-and-why-videoaudio-is-out-of-scope).

---

## 4. Licensing and attribution
- **Wikipedia's text is CC BY-SA**, so we do **not** copy wording from "Signs of AI writing" [R§1]. Patterns are written in our own words and cite the guide. If any verbatim text is ever needed, that file gets licensed CC BY-SA and the README says so.
- Ideas adapted from humanizer, stop-slop and slop-forensics (MIT) [R§4] are credited in the file that uses them and in the README.
- **CC-100 corpus terms** and any model licenses (LaBSE, mDeBERTa) are checked before tier-B lists or the `--deep` layer ship (to verify).
- The skill itself: MIT.

---

## 5. Repository layout

The full code layout, layers and contracts are in **[architecture.md §7](architecture.md#7-code-layout)**. The top level:

```
AIToHumanSkills/
├── reference.md                       # every source (done)
├── plan.md                            # this file: what we build and when
├── architecture.md                    # how it's built (done)
├── README.md                          # what, install, hardware profiles, tier table, limits, credits
├── LICENSE                            # MIT
├── .gitignore
├── .claude-plugin/
│   ├── marketplace.json               # one plugin, source "./"
│   └── plugin.json
├── skills/ai-to-human/
│   ├── SKILL.md                       # the §2 workflow; tells Claude which aitoh command to run
│   ├── references/                    # read by Claude, only as needed (prose, code, plans, slides, meaning-check, outputs, languages/*.md)
│   └── scripts/
│       ├── aitoh.py                   # one CLI: analyze | verify | pdf | image | doctor
│       ├── aitoh/                     # core/ (standard library) · adapters/ (optional) · data/ (rules + languages.json)
│       ├── requirements-output.txt    # [files]
│       └── requirements-deep.txt      # [deep]
├── tools/build_phrase_list.py         # maintainers only: tier-B builder
├── evals/                             # skill-creator cases + fixtures
└── tests/                             # pytest: unit + golden files + adapter contract tests
```

**Script names used elsewhere in this plan** (`detect_tells.py`, `check_meaning.py`, `make_pdf.py`, `edit_image.py`, `doctor.py`, `scriptinfo.py`) are the **logical components**. In the code they become `aitoh` subcommands and core modules; the mapping is in [architecture.md §7.1](architecture.md#71-script-names-in-planmd--cli-subcommands).

---

## 6. Build workflow

### Release scope
| | **v0.1 (ship first)** | **v0.2** | **v0.3** | **v0.4+** |
|---|---|---|---|---|
| Content | Prose, code, plans | + Slides (.pptx) | | |
| Files out | Text / Markdown | + **PDF mode A** (clean new PDF) | + **Image** editing; PDF mode B (same layout) | |
| Languages | English + Hindi tier A; **all 114 at tier C** (script handling, digits, sentence split, romanized Indic) | + Chinese tier A; tier-B lists for the 22 Indian + top-38 world languages | | + tier-B lists for ranks 39–100; native review B → A |
| Meaning check | Layers 1 + 2 | + Layer 3 (`--deep`) | | |

All five gaps get at least a basic version in v0.1, and v0.1 can ship to GitHub well before the full language rollout. **No release needs a GPU.**

### Phases
| Phase | Deliverable | Done when |
|---|---|---|
| **0. Setup** | `git init`, LICENSE, .gitignore, plugin manifests | Manifests load in a local `/plugin marketplace add` (`claude plugin validate` only if the CLI has it) |
| **1. Core skill** | SKILL.md (§2 workflow); prose.md, code.md, plans.md | A local install triggers for prose, code and plan requests |
| **2. Diagnose script** | `detect_tells.py` + `scriptinfo.py` + tests; **threshold calibration**; `doctor.py` (Basic checks) | Known tells are flagged in English fixtures; ≤10% of human fixtures are above the threshold; output is the same on every run; **Measure:** peak RAM + time on a 10-page document is recorded in §9 |
| **3. Meaning check** | `check_meaning.py` layer 1 + meaning-check.md + tests | Traps (changed number, dropped "not", must → may, Devanagari digit change, Tamil negative verb caught by layer 2) FAIL; faithful paraphrases PASS |
| **4. Languages** | `_generic.md`, `languages.json` (114), `hi.md` | Hindi + Hinglish fixtures flagged correctly and code-mixing kept; a tier-C language (e.g. Swahili) gets the generic flags; low-confidence Devanagari text triggers the "ask the user" step |
| **5. Evals + release v0.1** | `evals.json`, skill-creator run, README, first commit; GitHub repo **only with your OK** | Beats the no-skill baseline; installs with `/plugin marketplace add <you>/AIToHumanSkills` |
| **6. v0.2** | slides.md + .pptx support, zh.md, `--deep` layer 3, `build_phrase_list.py`, first tier-B lists, **`make_pdf.py` mode A** | Layer 3 thresholds set from evals; `hi.json` built and diffed against `hi.md`; **PDFs in English, Hindi, Tamil, Arabic and Chinese render correctly and pass the re-extract check**; `doctor.py --files --deep` works on Windows and on macOS or Linux; **Measure:** PDF mode A, OCR and `--deep` RAM and time recorded in §9 |
| **7. v0.3** | **`edit_image.py`**, PDF **mode B**, outputs.md | Slide screenshots and posters in English, Hindi and Arabic come out with the text replaced and **pass the re-OCR check**; stylized text gets flagged, not mangled; mode B reports pages that don't fit; **Measure:** image and mode B RAM and time recorded in §9 |
| **8. v0.4+** | Tier-B lists for ranks 39–100; native review | Each list is versioned; README tier table updated |

## 7. Maintenance workflow (tells keep changing)
Tells change with every model release [R§1 IEEE, R§4 plainly, Fast Company].
- **Every quarter:** re-run `build_phrase_list.py` against current models, diff against the old lists, retire phrases that no longer show up
- **Version every list** (`"built": "2027-03", "models": [...]`) so users know how fresh it is
- **GitHub issue templates:** "False positive" and "Missed tell", each with language and tier

## 8. Testing and verification
- **Unit (pytest):** detection for every script in §3 (including Zawgyi and romanized Hindi), digit normalization, sentence splitting, right-to-left handling, protected-item extraction, negation-type routing, score and verdict logic
- **Fixtures:** an AI-sounding and a human sample per content type. The human set **must include non-native English and Hinglish**, to measure false positives [R§3]
- **Meaning traps:** changing 1 number, dropping a negation (lexical and morphological), weakening a modal verb, or adding a claim must FAIL; a `[TODO]` placeholder must not
- **PDF tests:** text, scanned and mixed-script PDFs → mode A output re-extracted = the rewrite; a Devanagari conjunct (क्ष, त्र) and an Arabic joined word render correctly (checked by extraction **and** by eye on a rendered page)
- **Image tests:** flat-background slide, gradient poster, photo with a text overlay, stylized logo. The first three get edited and pass the re-OCR check; the logo gets flagged and returns text only
- **Resource measurement:** for each feature in §9, record peak RAM (`tracemalloc` + process RSS) and wall time on a fixed fixture set, on an **8 GB, 4-core machine without a GPU**. Replace the §9 estimates with these numbers before each release
- **Low-end check:** v0.1 runs on a 4 GB / 2-core machine; with `[files]` missing, the skill degrades gracefully and points to `doctor.py`
- **doctor.py tests:** simulate a missing Tesseract, missing RAQM, missing language pack and low RAM; each gives ✗ plus the right fix command
- **Local install:** `/plugin marketplace add D:\FrameWorkCode\AIToHumanSkills`, then one prompt each for prose, code, plan, Hindi, Hinglish and Tamil, **plus a PDF and an image**
- **skill-creator evals:** with vs without the skill, and tuning the description

## 9. Hardware requirements and install

> **Estimates, not measurements.** They come from typical library and model sizes, and they get **replaced with measured numbers** in Phases 2, 6 and 7 (see the "Measure" rows below). Claude itself runs on Anthropic's servers, so only the helper scripts use the user's machine.

### Measured (2026-12-06, Windows 11, 4 cores, 19.8 GB RAM, no GPU; `python tools/bench.py --files`)
| Command | Time | Peak RAM (Python process) |
|---|---|---|
| `analyze` short text / 10 pages | 0.25-0.3 s / 0.35 s | ~20 MB / 22 MB |
| `verify` short / 10 pages | 0.17 s / 0.29 s | ~18 MB |
| `pdf build` (Hindi) | 1.6 s | 61 MB + the Chromium process (~150-250 MB, not included) |
| `pdf extract` | 0.34 s | 45 MB |
| `image extract` (EasyOCR, models cached) | 15.6 s | 0.9 GB |
| `image build` (erase + draw + re-OCR) | 19.0 s | 0.93 GB |

**Versus the estimates below:** the core is lighter than estimated (20 MB vs 30-60 MB). Image editing is heavier (0.9 GB, 15-19 s vs 300-600 MB, 3-10 s), because OCR uses EasyOCR on PyTorch instead of Tesseract (architecture.md D9: Tesseract needs an admin install on Windows). Both still fit the **Files** profile (8 GB). First OCR use also downloads ~100 MB of models per language group.

### Resource use per feature (original estimates)
| Feature | Release | Peak RAM | CPU time (typical doc) | Disk | GPU |
|---|---|---|---|---|---|
| Core: rules + `detect_tells.py` + `check_meaning.py` layer 1 (standard library) | v0.1 | ~30–60 MB | < 1 s | < 5 MB | No |
| PDF mode A (WeasyPrint) | v0.2 | 150–400 MB | 2–5 s per 10 pages | ~100 MB + 10–30 MB fonts per script | No |
| PDF mode B (PyMuPDF) | v0.3 | 100–200 MB | 1–3 s per 10 pages | ~50 MB | No |
| Scanned-PDF OCR (Tesseract) | v0.2 | 200–400 MB | 2–5 s per page per language | 15–40 MB per language pack | No |
| Image edit (Tesseract + OpenCV + Pillow/RAQM) | v0.3 | 300–600 MB | 3–10 s per image | ~150 MB + language packs | No |
| Optional PaddleOCR | v0.3 | 1–2 GB | slower first start | ~500 MB | No |
| Optional `--deep` (LaBSE + mDeBERTa, PyTorch CPU) | v0.2 | 3–4 GB | 15–20 s load + 10–40 s per 2-page doc | ~4–5 GB | No (a GPU only speeds it up) |
| Tier-B builder | maintainers only | — | — | corpora in GBs | No; users never run it |

Claude Code itself adds roughly 300–500 MB of RAM.

### Hardware profiles (published in the README)
| Profile | Covers | Minimum | Recommended |
|---|---|---|---|
| **Basic** | Prose, code and plan rewriting (v0.1) | Any machine that runs Claude Code: 2 cores, 4 GB RAM, Python 3.9+ | Same |
| **Files** | + PDF and image output | 4 cores, 8 GB RAM, 1–2 GB free disk | 8 GB+, SSD |
| **Deep check** | + `--deep` layer 3 | 4 cores, 8 GB RAM, ~5 GB disk | 16 GB RAM, 8 cores |

**No profile needs a GPU.**

### Install in layers
| Layer | Install | Adds |
|---|---|---|
| Basic | Nothing beyond the plugin | Core skill; standard library only |
| `[files]` | `pip install -r scripts/requirements-output.txt` + Tesseract binary (`winget` / `brew` / `apt`) | PDF + image |
| `[deep]` | `pip install -r scripts/requirements-deep.txt` (CPU-only PyTorch wheel) | Layer 3 |

- **Downloads on first use, per language:** Noto fonts and Tesseract language packs are fetched only for the scripts a user actually processes, and cached. All fonts plus all packs up front would be well over 1 GB.
- **Every feature works without the optional layers:** when a layer is missing, the skill says what would be gained by installing it and continues with what it has. It never fails silently.

### `doctor.py`: check before running
`python scripts/doctor.py [--files] [--deep] [--lang hi,ta,ar]` checks:
- Python version, free RAM and free disk against the chosen profile
- Installed packages for `[files]` / `[deep]`
- **Tesseract** binary + the requested language packs
- **Pillow RAQM** support: draws a Devanagari conjunct (क्ष) and an Arabic joined word, then checks that they shaped correctly
- **WeasyPrint**, or the Chromium fallback, renders a test PDF that passes the re-extract check
- Noto fonts present for the requested scripts

It prints ✓ / ✗ for each check with the **exact command to fix it**. SKILL.md runs it automatically before the first PDF, image or `--deep` request, and whenever a run fails on a missing dependency.

### Platform notes
- **Windows:** WeasyPrint needs the GTK/Pango runtime. **Fallback: headless Chromium via Playwright** (~300 MB), which also shapes all scripts correctly. `doctor.py` picks whichever is available. Pillow RAQM needs the FriBiDi/HarfBuzz DLLs; without them, `doctor.py` blocks image editing for complex scripts instead of producing broken output.
- **macOS / Linux:** `brew` or `apt` packages cover everything.
- **claude.ai:** there's no local install, so file and deep features work only where its code-execution sandbox has the packages. The full feature set is realistically **Claude Code only**.

## 10. Honest limits (also in the README)
- It **cannot prove** whether a person or an AI wrote something, and it doesn't try [R§3]
- Slide and plan rules are based on weak evidence, and several are labeled unsourced heuristics [R§6, R§7]
- World ranks 39–100 are a **corpus-size proxy**, not a speaker ranking, and they favor languages with a large web presence (partly corrected by swapping in Fula, Lingala and Quechua)
- No source in [reference.md](reference.md) describes AI tells **specific to** Spanish, French, Dutch or most other languages. Those start at tier B or C
- Tier B and C languages have not been reviewed by native speakers; quality varies by language
- Comment-based code tells are fading in newer models [R§5 counterpoint]
- Layer 3 needs extra packages and downloads models (~1–2 GB)
- **PDF mode B** (same layout) is best effort: longer rewrites may not fit the original boxes, and those pages are reported
- **Image editing** only approximates the original font; stylized, handwritten or photographed text is flagged instead of edited. OCR quality varies by script, and it's weaker for low-resource Indian scripts
- PDF and image output need extra packages plus the Tesseract binary and its language packs. They run in Claude Code, and on claude.ai only where code execution has those packages
- **Video and audio are out of scope** (they need a GPU, and raise consent and deepfake concerns)
- Hardware figures in §9 are **estimates** until measured in Phases 2, 6 and 7. Windows needs extra system libraries for PDF and image output (GTK or Chromium, FriBiDi/HarfBuzz)
- The census figures and the CC-100 and model licenses are still to be verified

## 11. Open decisions for you
1. ~~Proxy bias~~: **decided**: Fula, Lingala and Quechua in; Breton, Romansh and Scottish Gaelic out.
2. **Name:** `ai-to-human` (proposed), or another?
3. **GitHub repo:** public under your account; when to create it?
4. **Native reviewers:** do you have people for Hindi, Marathi and other languages to promote B → A?
5. **Tier-B generation:** which LLM API to use for the samples, and what budget?
