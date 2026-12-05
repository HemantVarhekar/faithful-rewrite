# Plans

**Never invent owners, dates, estimates or metrics.** Missing specifics become `[TODO: owner]`, `[TODO: date]`, `[TODO: target]` and a short list of questions for the user. Placeholders are exempt from the meaning check.

Sources: reference.md R§7 (Toptal: everything sequential; UCD: generic actions; Thoughtbot: same plan as every competitor). Rules marked unsourced are our heuristics.

| Finding | Fix |
|---|---|
| `plan.sequential-only` | Mark real dependencies ("after 2") and what can run in parallel. Ask if unsure. |
| `plan.generic-action` ("Identify key stakeholders") | Replace with the concrete action **from the user's context**, else ask. |
| `plan.placeholder-metric` ("improve efficiency") | Ask for a target + baseline: "from X to Y by DATE". |
| `plan.generic-risk` ("scope creep") | Ask for project-specific risks; keep generic ones only if the user wants them. |
| `plan.missing-owner` / `plan.missing-dates` | Add `[TODO: owner]` / `[TODO: date]` per task; ask. |
| `plan.uniform-phases` (every phase "2 weeks") | Ask for real estimates. |
| Bold-label bullets, emoji headings | Plain lines; tables where comparison helps. |

## Shape of a good plan (adapt, don't impose)

1. Goal in one sentence, with the measure of done.
2. Tasks: what, owner, date or duration, dependency.
3. Real risks (specific to this project) and what happens if they hit.
4. Open questions.

## Example

Before:
```
### Phase 1: Discovery (2 weeks)
- **Research**: Conduct thorough research to improve efficiency
- Identify key stakeholders
### Phase 2: Execution (2 weeks)
- Monitor progress
**Risks:** scope creep, communication gaps.
```
After:
```
Goal: [TODO: target - e.g. cut onboarding time from X to Y days]

1. Interview 5 recent customers about onboarding - [TODO: owner], [TODO: date]
2. Draft the new checklist - [TODO: owner] (after 1)
3. Update the help-centre pages - [TODO: owner] (can run in parallel with 2)

Risks: [TODO: what could actually block this project?]
Questions: Who owns onboarding? Is there a deadline?
```
