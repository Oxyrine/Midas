# How well Midas understands a lender

Measured on 25 December 2026 with real Sarvam answers. Replay them with `uv run pytest -s -k real` (no key needed).

| Test lines | Exactly right | Lead to the same plan | Wrong yes let through |
| --- | --- | --- | --- |
| 40 typed lines, Hindi in Roman letters, Tamil and English | 38 | 39 | 0 |
| 14 lines the way Saaras writes them, Hindi in Devanagari | 13 | 14 | 0 |
| 16 fresh lines | 14 | 15 | 0 |
| 20 blind lines | 17 | 18 | 0 |
| 13 "we'll check first" lines | 4 | 5 | 0 |

"Same plan" treats *yes, if* like *yes*, and *unclear* like *needs approval*, because the planner does. A blocked reply that
opens the answer buttons counts as wrong here, unless the lender was pushing for money.

**Which scores were blind.** The first three sets guided the work. The blind lines were committed before the code that
reads them was changed. The old code got 15 of them right and the new code 17, **both with one wrong yes**: "We must see the
jewel first, only then can we say" (in Tamil) was heard as *yes, if*. The last set was written to study that mistake. 105B made it on 6 of
the 7 replies of that kind, and Prism stopped only one. The "answer later" check below now blocks all six, but it was tuned on these same
lines. Its margin is small, so expect some real replies to land on the wrong side. Nobody but the authors has tested any of
these lines.

## How a reply is read

A plain "sure", "haan ji" or "No." to a yes-or-no question, and a bare number to a question about a number, are read by plain code
and never reach Sarvam. "Ok", "haan, poochiye" and "haan?" may only mean "I'm listening", so they do. The scores above send every line to Sarvam.

1. **105B** lists the facts: who said yes, no or "I must ask", and every amount.
2. **Plain code** checks each fact. The quote must match the lender's words, and the page shows their words, not the model's
   copy. If a quote runs on into nonsense, its opening words still count when the lender said them. Of two answers on one topic, the
   less favourable counts. A fee said together with a yes becomes its own fact.
3. **105B again**, only if some of the lender's words are in no fact. A yes or no found this way needs Prism to hear it too.
4. **Prism** answers one combined request:
   - Is each yes really a yes? Under 0.5, it is blocked.
   - Is the lender pushing for money right now? At 0.8 or more, the yes is blocked.
   - Is the lender only promising an answer later? Two questions, averaged. At 0.5 or more, the yes is blocked.
   - Is an open answer "I must ask someone" or a dodge? Neither can become a yes.
   - What is this number that 105B left out? Code finds the number, including days in Hindi and Tamil words, and Prism only
     says what it is.

When a yes is blocked, or Prism cannot be reached to check it, nothing is applied and Midas shows the answer buttons. Every
amount is still read back and accepted.

## Replies that are not an answer

Added on 27 December 2026. Until then "Who is this?" was written down as an unclear answer, and Meena's own words were matched
against a list of yes and no words only. Now, when the facts settle nothing, one more Prism question asks what the person is doing:
asking who is calling, asking for a repeat, asking about the gold, asking why, asking to wait, asking for money, not knowing, or
something else. Midas's reply is a fixed line with the family's own figures, never written by AI, and then the question comes again.

| Test lines (`data/casual_lines.json`) | As wanted | Wrong yes let through |
| --- | --- | --- |
| 39 lines that guided the work | 38 | 0 |
| 28 blind lines, first run | 24 | 0 |
| The same 28 after the fixes they led to, so no longer blind | 24 | 0 |

Most misses end in "Please tell me yes or no", which costs a turn and writes nothing down. The authors wrote all of these lines too.

**A yes from Prism alone never settles anything.** In a live try it took "three days max" for Meena accepting a fee of ₹750. So a
lender's yes, a read-back and Meena's accept each need plain words ("yes", "fine, use that"). Prism's yes counts only when Meena is asked
whether to carry on with the calls. Its no counts for the read-back, for accepting and for carrying on.

## Tried and dropped

| Idea | Why it was dropped |
| --- | --- |
| One form with a slot for each topic | Often came back blank or filled in topics nobody mentioned: 17 of 38 |
| Asking for the quote before the answer | The model wrote an empty quote, then "not said": 2 of 41 |
| Letting Prism add refusals 105B missed | After a bare "Nahi" it was 81% sure of a refusal nobody had asked about, and a no is final |

## Known gaps

- "First we'll test it, then we'll take it" is a real *yes, if*, but 2 of 4 such replies are blocked and need a click.
- "Le sakte hain, testing mein teen din lagenge" is heard as *yes, if* instead of *yes*. The plan is the same.
- A reply that says nothing at all ("our company is very old, don't worry") gives no facts, so the buttons open.

A median turn takes 0.2 seconds for 105B and 0.07 for Prism, and costs about 0.01 credits. The second reading adds another 0.2.
