# Meaning check

Three layers (plan.md G5). Layer 1 is the script; layer 2 is you; layer 3 is optional.

## Layer 1: `verify` (script)

Compares protected facts: numbers (any script's digits, CJK numerals, %, currency), dates/months, URLs, e-mails, inline code, quoted text, names (Latin script, not sentence-initial), negation counts (where the language has separate negation words) and modal strength (must / should / may).

| Verdict | Meaning | Your action |
|---|---|---|
| **FAIL** | A hard fact was lost, changed or invented; or a must↔may swap | Fix exactly the listed issues; re-verify (max 2 loops). |
| **REVIEW** | Soft signal: a modal disappeared, a new name or quote appeared, Chinese negation count changed, semantic drift (layer 3) | Resolve in layer 2: is it filler or a real change? |
| **PASS** | Nothing changed among protected facts | Still do layer 2. |

`[TODO: …]` placeholders are exempt.

Known blind spots of layer 1 (so layer 2 must cover them): names at the start of a sentence; names in non-Latin scripts; negation built into the verb (Japanese, Tamil, Telugu, Kannada, Malayalam, Turkish, Korean, Finnish, Hungarian…); paraphrased numbers ("a dozen" vs "12"); meaning changes without any changed fact word.

## Layer 2: claim check (you)

1. List the **atomic claims** in the original: who/what does what, how much, when, under which condition, with which certainty (must / should / may / might).
2. For each, find it in the rewrite. Mark: kept · dropped · weakened · strengthened · changed.
3. List claims in the rewrite that are **not** in the original: these are inventions → remove (unless they are TODO placeholders or questions).
4. Negation: for every negative claim in the original ("did not pass", 合格しなかった), confirm the rewrite is still negative.
5. Fix every non-"kept" item, then report: "Claims: A in original → B in rewrite; none added, none weakened".

Filler is not a claim: "It is important to note that" carries no fact. Dropping an obligation that was filler ("teams must delve into their workflows") is fine; dropping a real requirement ("the form must be signed by 5 May") is not.

## Layer 3: semantic scoring (planned for v0.2, not available yet)

LaBSE similarity + multilingual NLI in both directions (CPU only, ~4-5 GB of models). Not shipped in v0.1:
`verify --deep` reports `layer3.status: "not-implemented"`. Layers 1 + 2 are the meaning check; don't tell the
user a semantic check ran.
