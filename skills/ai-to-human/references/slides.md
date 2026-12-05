# Slides (text only in v0.1)

v0.1 works on slide **text** (an outline, Markdown/Marp, or text the user pastes or that you extract from a .pptx with the `pptx` skill). Writing back into .pptx arrives in v0.2.

Evidence for slide tells is weak (blogs, reference.md R§6); treat these as quality rules, not detection.

| Pattern | Fix |
|---|---|
| Bullet walls with no hierarchy (R§6) | Fewer bullets; one idea per slide. |
| Invented storyline or filler slides (R§6) | Flag slides whose content isn't in the user's input; ask before keeping. |
| Gradient title / oversized text (R§6) | Mention it; you can't fix visuals in text mode. |
| Topic-label headline "Market Overview" (unsourced) | Use a claim headline **only if that claim is already on the slide**; otherwise ask. Never invent the claim. |
| Same Overview→Benefits→Challenges→Conclusion arc (unsourced) | Suggest the arc the content needs (problem → evidence → ask). |
| "Thank you! Questions?" closer (unsourced) | End on the decision or next step, if the input states one. |

Run the meaning check on the whole deck text; numbers on slides are protected like anywhere else.
