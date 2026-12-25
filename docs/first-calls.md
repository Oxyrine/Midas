# First real Sarvam calls, 25 December 2026

Ledger total: 4.73 credits. Rerun with `scripts/first_calls.py`; saved answers cost nothing.
The speech tests here used Bulbul's own voice, not a person's.

| Question | Result | What Midas does |
| --- | --- | --- |
| Does strict JSON accept `enum`? | Yes, on `/v2` | Keeps the `enum` lines |
| Does 105B run on `/v2` with reasoning off? | Yes: 15 output tokens, 992 ms | Uses Token Factory for all chat |
| Does Prism tell a yes from a maybe? | Yes, when it is given the full question. Without it, a clear yes scored 0.13 | Sends question and answer together |
| Is 0.5 a fair Prism threshold? | On eight test answers, each yes scored 0.84 or more (yes + yes_if) and the rest 0.32 or less | Starts at 0.5; checked on all 40 lines next |
| Which script does `codemix` return? | Hindi in Devanagari, English words in Latin, amounts as digits | Matches yes and no in every script |
| Are amounts heard correctly? | 20400, 499, 1999 and 490 all right, in `codemix` and `transcribe` | Uses `codemix` for now; real voices still to test |
| Does Bulbul read amounts well in Tamil? | "₹20,400" ends in the English "rupees". "20,400 ரூபாய்" is fully Tamil | Speaks "20,400 ரூபாய்", shows "₹20,400" |
| Can Bulbul read Hindi in Roman letters? | Mostly, but "Haan" was heard back as the letters H-A-N | Tests each fixed line before saving it |
| Does Translate work? | Yes, but one Tamil request came back in English and marked successful. Removing a colon fixed it | Refuses text that comes back unchanged |
| Does Document AI read the notice? | All five fields right in 5.6 s | Uses it as planned |
| Does Dictate drop false starts? | Yes: "50,000, no no, 60,000" became 60,000. The amount is a string with a comma | Parses the amount in code |
| `language_code` for Bulbul? | Accepted | No change |

## Still to check

- Real voice clips through `codemix` and `transcribe`
- A WebM clip from a browser
- Which voices to use
- Whether the dashboard agrees with the ledger, and so whether one credit is ₹1
