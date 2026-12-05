# References: spotting AI-written writing, code, slides and plans

Every source gathered while researching the **ai-to-human** skill, grouped by topic.
Each group says how strong its evidence is. No single sign proves something was written by AI.

> Used by: **[plan.md](plan.md)** (cites these sections as **R§1–R§12**) and **[architecture.md](architecture.md)**.

---

## 1. Prose: signs of AI writing (strongest evidence)

| Source | What it gives |
|---|---|
| [Wikipedia: Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) | The best public field guide. It covers inflated language ("stands as a testament", "plays a vital role"), promotional tone, editorial commentary, formatting habits and invented citations. It treats each sign as weak evidence on its own. |
| [Wikipedia: WikiProject AI Cleanup](https://www.wikipedia.org/wiki/Wikipedia:WPAIC) | The volunteer project behind the guide, started in 2023. |
| [TechCrunch: The best guide to spotting AI writing comes from Wikipedia](https://techcrunch.com/2025/11/20/the-best-guide-to-spotting-ai-writing-comes-from-wikipedia/) | Coverage of the guide. |
| [IEEE Spectrum: Wikipedia's AI writing cleanup](https://spectrum.ieee.org/wikipedia-wikiproject-ai-writing-cleanup) | Coverage; notes the tells are moving from clichés toward structure. |
| [The Decoder: How to spot AI writing, according to Wikipedia editors](https://the-decoder.com/heres-how-to-spot-ai-writing-according-to-wikipedia-editors/) | Coverage. |
| [FlowingData: Signs of AI writing on Wikipedia](https://flowingdata.com/2025/10/20/signs-of-ai-writing-on-wikipedia/) | Coverage. |
| [Kobak et al.: Delving into LLM-assisted writing in biomedical publications through excess vocabulary (arXiv)](https://arxiv.org/abs/2406.07016v5) / [PMC, Science Advances 2025](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12219543/) | Measured over 15M PubMed abstracts: "delves" is 28× above expected, plus "underscores" and "showcasing". At least 13.5% of 2024 abstracts show LLM assistance. |
| [Why Does ChatGPT "Delve" So Much?](https://arxiv.org/abs/2412.11385) | Identifies 21 words LLMs overuse and tests whether training on human feedback (RLHF) causes it. |
| [Survey: linguistic differences between LLM and human text](https://www.arxiv.org/pdf/2510.05136) | Survey of the differences at the output level. |
| [Times Higher Education: ChatGPT drives rise of "flowery language" in journal abstracts](https://www.timeshighereducation.com/node/737694) | Coverage of the vocabulary studies. |

## 2. Statistical detectors (how they work)

| Source | What it gives |
|---|---|
| [GLTR](http://gltr.io) | Visualizes how predictable each token is. AI text keeps choosing high-probability words. |
| [DetectGPT (arXiv 2301.11305)](https://arxiv.org/abs/2301.11305) | Zero-shot detection based on the shape of the probability curve. |
| [Binoculars (arXiv 2401.12070)](https://arxiv.org/abs/2401.12070) | Zero-shot detection comparing two models' perplexity. |

## 3. Why detectors fail (the basis for the skill's ethics)

| Source | What it gives |
|---|---|
| [Stanford HAI: AI detectors biased against non-native English writers](https://hai.stanford.edu/news/ai-detectors-biased-against-non-native-english-writers) | Liang et al. 2023: 61% of TOEFL essays by non-native students were flagged as AI-generated. |
| [RAID benchmark (arXiv 2405.07940)](https://arxiv.org/pdf/2405.07940) | A test of how robust detectors are. Its authors oppose using detectors for discipline or punishment. |
| [BAID: bias benchmark for AI detectors (arXiv 2512.11505)](https://arxiv.org/html/2512.11505v1) | Bias tests across dialect and how formal the writing is. |
| [Two-dimensional detection: decoupling content and expression (arXiv 2503.00258)](https://arxiv.org/pdf/2503.00258) | Reduces bias against non-native writers only modestly. |
| [DZone: Identify AI-generated code](https://dzone.com/articles/identify-ai-generated-code) | Detectors applied to code perform poorly. |

## 4. Existing public skills and tools (competitors, and things to learn from)

### Claude skills that rewrite prose
| Repo | Notes |
|---|---|
| [blader/humanizer (mirror)](https://github.com/c-b-g-m/blader-humanizer) | Claude Code skill based on the Wikipedia guide; about 24–29 patterns depending on version. Forks: [wey-gu](https://github.com/wey-gu/humanizer), [jooray](https://github.com/jooray/humanizer), [lanxkk](https://github.com/lanxkk/humanizer), [smashingtags](https://github.com/smashingtags/humanizer) |
| [Humanizer skill guide (agentpedia)](https://agentpedia.codes/blog/humanizer-claude-code-skill-guide) | Usage guide. |
| [Botmonster: Humanizer borrows Wikipedia's list](https://botmonster.com/ai/remove-ai-writing-patterns-humanizer-skill/) | Coverage. |
| [hardikpandya/stop-slop](https://github.com/hardikpandya/stop-slop) | SKILL.md plus three reference files: phrases to cut, structures to avoid, before/after examples. |
| [DEV: stop-slop, a skill file that teaches AI to remove its own tells](https://dev.to/wonderlab/one-open-source-project-a-day-no-78-stop-slop-a-skill-file-that-teaches-ai-to-eliminate-its-2nci) | Coverage. |
| [Flavio Copes: Choosing anti-slop skills for writing and code](https://flaviocopes.com/anti-slop/) | Comparison of these skills. |
| [Gaurav Tiwari: stop-slop for design and code](https://gauravtiwari.org/stop-slop-ai-slop/) | Applies the same idea to design and code. |
| [Mapika/plainly](https://github.com/Mapika/plainly) | Claude Code plugin that scores prose; its author notes the score drops on newer models. |
| [petergyang/no-ai-slop](https://raw.githubusercontent.com/petergyang/no-ai-slop/main/README.md) | Another anti-slop skill. |

### Data-driven lists and linters
| Repo | Notes |
|---|---|
| [sam-paech/slop-forensics](https://github.com/sam-paech/slop-forensics) | Profiles which words and phrases LLMs overuse relative to humans. MIT licensed. **The method behind the tier-B language lists.** |
| [Antislop paper (arXiv 2510.15061)](https://arxiv.org/abs/2510.15061) / [ICLR 2026 poster](https://iclr.cc/virtual/2026/poster/10008156) | Some patterns appear more than 1,000× more often in LLM output than in human text. |
| [sam-paech/antislop-sampler](https://github.com/sam-paech/antislop-sampler) · [antislop-vllm](https://github.com/sam-paech/antislop-vllm) · [slop-score](https://github.com/sam-paech/slop-score) | Related tools. |
| [slop-guard](https://eric-tramel.github.io/blog/2026-02-18-slop-guard) ([crate](https://docs.rs/crate/slop-guard/0.3.0)) | About 80 regex rules, scored 0–100. |
| [aaazzam/dslop](https://github.com/aaazzam/dslop) | Flags em-dashes, "not X, it's Y" constructions and sentence rhythm that is too even. |
| [defluff (PyPI)](https://pypi.org/project/defluff/) | Scores removable filler. |
| [unslopify (PyPI)](https://pypi.org/project/unslopify/) | A tool for removing slop from text. |
| [slopless (npm, textlint)](https://socket.dev/npm/package/slopless/overview/0.2.34) | Compares itself to the Vale prose linter. |
| [cfregly/claude-deslop](https://awesome.ecosyste.ms/projects/github.com%2Fcfregly%2Fclaude-deslop) | Deterministic linter for Claude Code. |
| [slopscore (PyPI)](https://pypi.org/project/slopscore/) | Scores commits and PRs; deliberately avoids claiming "this is AI". |
| [Fast Company: tools for when your writing sounds like AI](https://www.fastcompany.com/91599906/worried-your-writing-sounds-like-ai-these-tools-can-help) | Roundup; notes the tells keep changing. |
| [DEV: I tested an AI slop detector and it flagged my own writing](https://dev.to/hermestomagent/i-tested-an-ai-slop-detector-it-flagged-my-own-writing-2lo4) | Example of a false positive. |

## 5. Code (research exists, but no practical checklist)

| Source | What it gives |
|---|---|
| [Whodunit: Human vs GPT-4 code (arXiv 2403.04013)](https://arxiv.org/html/2403.04013v1) | 140 style features: AI code has more blank lines and helper functions, while humans use shorter identifiers. |
| [Multilingual code stylometry (arXiv 2412.14611)](https://arxiv.org/pdf/2412.14611) | About 84% accuracy across 10 programming languages; dataset of 121k snippets. |
| [I Know Which LLM Wrote Your Code Last Summer (arXiv 2506.17323)](https://arxiv.org/html/2506.17323v1) | Works out which model wrote a piece of code. |
| [Detecting LLM-generated Java with discretized nested bigrams (arXiv 2502.15740)](https://arxiv.org/html/2502.15740v1) | Feature-based detection for Java. |
| [Whitespace and handcrafted features (arXiv 2601.19264)](https://arxiv.org/pdf/2601.19264) | |
| [NeurIPS 2026: Interpretable stylometric detection under distribution shift](https://neurips.cc/virtual/2026/157911) | |
| [Where is self-admitted LLM code on GitHub? (arXiv 2406.19544)](https://arxiv.org/pdf/2406.19544) | Code comments that say "generated by ChatGPT/Copilot". |
| [Inaccurate descriptions in LLM code comments (arXiv 2406.14836)](https://arxiv.org/pdf/2406.14836) | Comments that don't match what the code does. |
| [DEV: 7 signs Python was written by an AI](https://dev.to/dev_tips/was-this-python-written-by-a-human-or-an-ai-7-signs-to-spot-llm-generated-code-3370) | Comments that narrate the obvious. |
| [Level Up: 9 dead giveaways that AI wrote this code](https://levelup.gitconnected.com/9-dead-giveaways-that-ai-wrote-this-code-a9fee49fff78) | Checklist. |
| **Counterpoint:** [DEV: AI code doesn't look like AI code anymore](https://dev.to/yuvrajangadsingh/i-scanned-a-1k-star-cursor-project-ai-code-doesnt-look-like-ai-code-anymore-1lck) | Comment-based tells are fading; structural signs matter more. |

## 6. Slides (weak evidence: blogs only)

| Source | What it gives |
|---|---|
| [DEV: How to make AI presentations that don't look AI-generated](https://dev.to/superdots/how-to-make-ai-presentations-that-dont-look-ai-generated-bhk) | Template defaults, oversized gradient title slides, slides of bullets with no hierarchy. |
| [Plus AI: AI slides that don't look like AI slop](https://plusai.com/blog/how-to-make-ai-slides-that-dont-look-like-ai-slop/index.md) | |
| [Everyday AI: hands-on comparison of 9 AI slide tools](https://read.youreverydayai.com/p/ep-790-how-to-make-slides-with-ai-hands-on-comparison-with-the-9-most-popular-options) | Invented storylines and missed key points. |
| [Prezi: AI-generated slides](https://prezi.com/blog/ai-generated-slides/) | Vendor's view. |

## 7. Plans (weakest evidence: blogs only)

| Source | What it gives |
|---|---|
| [Thoughtbot: ChatGPT is writing the same product plan for your competitors](https://thoughtbot.com/blog/chatgpt-is-writing-the-same-product-plan-for-your-competitors) | Generic plans that look the same across companies. |
| [Toptal: ChatGPT for project management](https://www.toptal.com/project-managers/project-management-consultant/chatgpt-for-project-management) | Tasks listed in sequence even when they could run in parallel. |
| [UCD Professional Academy: AI as your project sidekick](https://www.ucd.ie/professionalacademy/resources/taking-projects-to-the-next-level-ai-as-your-new-sidekick) | Produces generic sets of actions. |
| [MPUG: Transform your project planning with ChatGPT](https://mpug.com/transform-your-project-planning-with-chatgpt) | Output that is "almost a plan" but not quite. |
| [ProjectManager: ChatGPT project planning](https://www.projectmanager.com/blog/chatgpt-project-planning) | |
| [ProductPlan: ChatGPT and product management](https://www.productplan.com/blog/chatgpt-product-management) | |
| [Digital Project Manager: realistic plans using AI and humans (PDF)](https://thedigitalprojectmanager.com/mp-files/handbook-creating-realistic-project-plans-using-ai-and-humans.pdf/) | |

## 8. Detecting AI text in other languages

| Source | What it gives |
|---|---|
| [M4GT-Bench (ACL 2024)](https://aclanthology.org/2024.acl-long.218) · [arXiv](https://arxiv.org/abs/2402.11175v2) | 9 languages, 6 domains, 9 generators. Humans guess the generator at near-random accuracy. Code: github.com/mbzuai-nlp/M4GT-Bench |
| [MULTITuDE (EMNLP 2023)](https://aclanthology.org/2023.emnlp-main.616) · [arXiv](https://arxiv.org/abs/2310.13606) | 74k texts in 11 languages, including Arabic, Chinese, Russian and Ukrainian. Code: github.com/kinit-sk/mgt-detection-benchmark |
| [Counter Turing Test CT², Hindi (EMNLP 2024 Findings)](https://arxiv.org/abs/2407.15694) · [code](https://github.com/ishank31/Counter_Turing_Test) · [IIIT project page](https://precog.iiit.ac.in/projects/counter_turing_test) | 26 LLMs, plus a Hindi AI Detectability Index. |
| [IndicDetect: Hindi, Telugu, Tamil (arXiv 2608.29919)](https://arxiv.org/pdf/2608.29919) | Cross-lingual detection across three Indic languages. |
| [TRIDENT and SHAKTI: Hindi AI-text detection (arXiv 2610.41232)](https://arxiv.org/pdf/2610.41232) | |

## 9. Non-English AI tells

| Source | What it gives |
|---|---|
| [Yage: Where the "AI flavor" in Chinese writing comes from](https://yage.ai/share/ai-chinese-translationese-en-20260418.html) ([中文](https://yage.ai/share/ai-chinese-translationese-20260418.md)) | Translationese: Chinese words on an English sentence skeleton. **The basis for the general "English skeleton" check.** |
| [CSSN: 智能写作的"AI味"问题](https://www.cssn.cn/skgz/bwyc/202607/t20260703_6057355.shtml) | Tells at the word, sentence and structure levels: 首先/其次/总之, 值得注意的是, 由此可见, 具有重要意义. |
| [Claude Code HQ: Chinese AI writing style audit](https://www.claudecodehq.com/playbooks/chinese-ai-writing-style-audit) | An 11-rule checklist. It notes that almost every de-slop guide covers English only. |
| [Futurism: ChatGPT's weird Chinese](https://futurism.com/artificial-intelligence/chatpgt-weird-chinese) | Mode collapse; annotators favoring familiar phrasing. |
| [AI Directory: Chinese ChatGPT users complain about repeated phrases](https://aidirectory.com/news/chinese-chatgpt-users-complain-repeated-phrases) | |
| *Gap:* no source found for Japanese AI tells | |

## 10. Language resources (scope: top 100 + Indian languages)

| Source | What it gives |
|---|---|
| [Ethnologue 200](https://Ethnologue.com/insights/ethnologue200) | The standard ranking of the world's largest languages. The full table is paid (~$249), and the page refuses automated access. |
| [Wikipedia: languages by total number of speakers](https://en.wikipedia.org/wiki/List_of_languages_by_total_number_of_speakers) | **Ethnologue 2026**, 38 languages with 50M+ total speakers. **Source for world ranks 1–38 in plan.md.** No free ranking goes below 50M. |
| [Wikipedia: languages by number of native speakers](https://en.wikipedia.org/wiki/List_of_languages_by_number_of_native_speakers) | Ethnologue 2026, 29 languages with 50M+ native speakers. |
| [Britannica: languages by total number of speakers](https://www.britannica.com/topic/languages-by-total-number-of-speakers-2228881) | |
| [CC-100 corpus (statmt.org)](https://data.statmt.org/cc-100/) | Web text in 100+ languages, with file sizes (116 files, including romanized Hindi, Bengali, Urdu, Telugu and Tamil, and Zawgyi Burmese). **Source for world ranks 39–100 in plan.md (corpus-size proxy)** and for tier-B human corpora. Licence terms still to verify. |
| [XLM-R paper (Conneau et al., arXiv 1911.02116)](https://arxiv.org/abs/1911.02116) | The paper that introduced CC-100. |
| [AI4Bharat IndicTrans2](https://github.com/AI4Bharat/IndicTrans2) · [paper](https://arxiv.org/abs/2305.16307) | Covers all 22 scheduled Indian languages; source of the IndicCorp v2 and BPCC corpora. |

## 11. Checking that a rewrite kept the meaning

| Source | What it gives |
|---|---|
| [AlignScore (ACL 2023)](https://aclanthology.org/2023.acl-long.634.pdf) | Factual-consistency scoring; outperforms LLM-based judges. |
| [Babakov et al.: NLI-based content preservation (ACL SRW 2022)](https://aclanthology.org/2022.acl-srw.23.pdf) | Checks entailment in both directions. **The method behind layer 3.** |
| [LaBSE (arXiv 2007.01852)](https://arxiv.org/abs/2007.01852) · [Hugging Face](https://huggingface.co/setu4993/LaBSE) · [Google blog](https://www.research.google/blog/language-agnostic-bert-sentence-embedding/) | Sentence embeddings for 109 languages that work across languages. |
| [mDeBERTa-v3-base-mnli-xnli](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-mnli-xnli) | NLI in about 100 languages (fine-tuned on 15). |
| [mDeBERTa-v3-base-xnli-multilingual-nli-2mil7](https://huggingface.co/MoritzLaurer/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7) | NLI fine-tuned on 27 languages. |
| [Factual consistency in data-to-text generation (arXiv 2411.19203)](https://arxiv.org/pdf/2411.19203) | Notes that BERTScore correlates poorly with factual accuracy. |

## 12. Output files: PDF and image (and why video/audio is out of scope)

### Existing skills found on GitHub
| Source | What it gives |
|---|---|
| [Anthropic `pdf` skill (anthropics/skills)](https://smithery.ai/skills/anthropics/pdf) · [listing](https://lobehub.com/skills/anthropics-skills-pdf) | Reads, creates and fills PDFs (pypdf, reportlab). Its license is listed as proprietary, so **call it, don't copy it**. A Tessl review notes its REFERENCE.md and FORMS.md files are missing ([review](https://tessl.io/registry/skills/github/anthropics/skills/pdf/quality)). |
| [RunComfy image-edit skill](https://skillstore.io/skills/agentspace-so-image-edit) | Sends in-image text rewrites to GPT Image Edit, an external paid API. The basis for the optional AI mode. |
| [RunComfy image-inpainting skill](https://skillselion.com/skills/agentspace-so/runcomfy-agent-skills/image-inpainting) · [gemskills edit-image](https://skills.sh/b-open-io/gemskills/edit-image) | Mask-based inpainting. |
| [jlouage/Image-Editing-Claude-Skill](https://github.com/jlouage/Image-Editing-Claude-Skill) | Local Pillow-based resize, crop and text watermark. Adds text but can't remove it. |
| *Gap:* no skill found that does OCR → erase → redraw in a matching font | This is why we build `edit_image.py`. |

### Libraries for our pipeline (official project pages; not part of the earlier research)
| Library | Role |
|---|---|
| [PyMuPDF](https://pymupdf.readthedocs.io/) | PDF text extraction; mode B redact-and-insert |
| [pypdf](https://pypdf.readthedocs.io/) | PDF reading |
| [WeasyPrint](https://weasyprint.org/) | HTML → PDF with HarfBuzz shaping, so complex scripts render correctly |
| [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) | Default OCR; ships language packs for Indic and other scripts |
| [PaddleOCR](https://github.com/PaddlePaddle/PaddleOCR) | Optional, stronger OCR |
| [OpenCV inpainting tutorial](https://docs.opencv.org/4.x/df/d3d/tutorial_py_inpainting.html) | Erasing text on textured backgrounds (Telea method) |
| [libraqm](https://github.com/HOST-Oman/libraqm) | Complex-script layout for Pillow; without it, Devanagari and Arabic text breaks |
| [Google Noto fonts](https://fonts.google.com/noto) | Fonts covering every script in scope |

### Video and audio (researched, **out of scope**: needs a GPU, plus consent and deepfake concerns)
| Source | What it gives |
|---|---|
| [browser-use/video-use](https://github.com/browser-use/video-use) · [kajisho5/ffmpeg-skill](https://raw.githubusercontent.com/kajisho5/ffmpeg-skill/main/README.md) · [6missedcalls/video-editing-skill](https://github.blesdmm.dns-dynamic.net/6missedcalls/video-editing-skill) · [disler video-processor](https://skillsmp.com/fr/skills/disler-claude-code-hooks-multi-agent-observability-claude-skills-video-processor-skill-md) | Claude Code video editing skills (ffmpeg, Whisper captions) |
| [Kapwing: edit videos with Claude Code](https://www.kapwing.com/resources/how-to-edit-videos-with-claude-code-free-ai-video-editing-skill/) · [MindStudio: video editing skill](https://www.mindstudio.ai/blog/claude-code-video-editing-skill) | Tutorials |
| [Softcatala open-dubbing](https://github.com/Softcatala/open-dubbing) · [Union.ai open-source dubbing](https://www.union.ai/blog-post/open-source-video-dubbing-using-whisper-m2m-coqui-xtts-and-sad-talker) · [OmniVoice Studio](https://kdnuggets.com/getting-started-with-omnivoice-studio) · [DEV: Whisper + XTTS + FFmpeg pipeline](https://dev.to/masonwritescode/build-an-ai-dubbing-pipeline-faster-whisper-xtts-v2-ffmpeg-114h) | Re-voicing pipelines |
| [VideoRetalking](https://dev.to/dibi8/videoretalking-72k-stars-3e2l) · [Wav2Lip](https://best-of-web.builder.io/library/Rudrabha/Wav2Lip) · [LipDub](https://www.mindstudio.ai/blog/lipdub-open-source-multilingual-lip-sync-ai-video) | Lip-sync (needs a GPU) |

---

## To verify before citing
These are known from memory but were **not confirmed by search** in this research. Check each before relying on it.
- Google SynthID Text: watermarking text at generation time (open-sourced 2024)
- GlotLID: language identification for 1,600+ languages
- 2011 Census of India: 121 languages (22 scheduled + 99 non-scheduled) and about 19,500 mother tongues
- OpenAI's withdrawal of its AI text classifier for low accuracy (July 2023)
- Star counts and pattern counts for the repos above come from third-party pages. Confirm them on GitHub.
- CC-100 licence/terms of use, and LaBSE / mDeBERTa model licences, before shipping tier-B lists or `--deep`
- Whether IndicCorp v2 covers Bodo, Dogri, Kashmiri, Konkani, Maithili, Manipuri and Santali (none of them are in CC-100)
- Wikipedia "Signs of AI writing" licence is CC BY-SA (standard for Wikipedia text; confirm on the page footer)
