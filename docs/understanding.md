# How well Midas understands a lender

Measured on 25 December 2026 with real Sarvam answers. Replay them with `uv run pytest -s -k real` (no key needed).

| Test lines | Exactly right | Lead to the same plan | Wrong yes let through |
| --- | --- | --- | --- |
| 40 typed lines, Hindi in Roman letters, Tamil and English | 35 (target 38) | 36 | 0 |
| 14 lines the way Saaras writes them, Hindi in Devanagari | 13 | 14 | 0 |
| 16 fresh lines | 14 | 15 | 0 |

"Same plan" treats *yes, if* like *yes*, and *unclear* like *needs approval*, because the planner does.

The prompt was tuned on the first two sets. The fresh lines were written after the prompt was frozen. Their first score was
12 of 16, **with one wrong yes**: "Yes yes madam, no problem at all, first you transfer the money." The money check below was
added because of it, and a missed closing amount was fixed. So 14 of 16 is no longer a blind score. Nobody but the authors
has tested these lines.

## How a reply is read

1. **105B** lists the facts: who said yes, no or "I must ask", and every amount.
2. **Plain code** checks each fact. The quote must match the lender's words, and the page shows their words, not the model's copy.
   Of two answers on one topic, the less favourable counts. A fee said together with a yes becomes its own fact.
3. **Prism** answers one combined request:
   - Is each yes really a yes? Under 0.5, it is blocked.
   - Is the lender pushing for money right now? At 0.8 or more, the yes is blocked.
   - What is this number that 105B left out? Code finds the number, and Prism only says what it is.

When a yes is blocked, nothing is applied and Midas shows the answer buttons. Every amount is still read back and accepted.

## Tried and dropped

| Idea | Why it was dropped |
| --- | --- |
| One form with a slot for each topic | Often came back blank or filled in topics nobody mentioned: 17 of 38 |
| Asking for the quote before the answer | The model wrote an empty quote, then "not said": 2 of 41 |
| Letting Prism add refusals 105B missed | After a bare "Nahi" it was 81% sure of a refusal nobody had asked about, and a no is final |

## Known gaps

- "Na extra gold lete hain, na doosre loans": only the first refusal is recorded, so Midas may ask one more question.
- "Haan, lekin fee nineteen ninety-nine hogi", typed in Roman letters: the fee is found but the yes is missed. The
  Devanagari version works.
- Days in Hindi words are sometimes missed.

A median turn takes 0.2 seconds for 105B and 0.07 for Prism, and costs about 0.01 credits.
