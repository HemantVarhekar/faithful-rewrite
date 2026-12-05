# English (en, en-US, en-GB) - tier A-draft

Rules: `en.*` in scripts/aitoh/data/rules (hand-written, R§1, R§4) and `en.mined*` (mined from HC3 with the slop-forensics method, R§4).

## US vs UK
`analyze` reports `en-US`, `en-GB` or `en` (no evidence). **Keep the author's variant**:

| US | UK |
|---|---|
| color, favorite, behavior | colour, favourite, behaviour |
| center, theater, fiber | centre, theatre, fibre |
| analyze, traveled, canceled | analyse, travelled, cancelled |
| defense, license (noun), catalog | defence, licence (noun), catalogue |
| gray, tire, aluminum, jewelry | grey, tyre, aluminium, jewellery |
| apartment, elevator, vacation | flat, lift, holiday |
| "on the weekend", MM/DD/YYYY | "at the weekend", DD/MM/YYYY |

`-ize` vs `-ise`: both occur in UK English (Oxford spelling uses -ize); follow the author. If `en.spelling-consistency` fires, the text mixes both: make it consistent with whichever the author used more.

## Most common tells
Chatbot framing ("I hope this helps", "Let me know if you have any other questions"); "There are a few reasons why…"; "It's important to note/remember that…"; "plays a crucial role"; "delve into"; Moreover/Furthermore/Additionally; "In conclusion"; "not only… but also"; bold-label bullets.

## Example (en-GB)
Before: *There are a few reasons why the centre's programme was cancelled. It's important to note that funding plays a crucial role. Overall, the decision underscores the importance of planning.*
After: *The centre cancelled the programme mainly because the funding ran out.*
(If the source gave more reasons, keep them; don't drop facts to make it shorter.)
