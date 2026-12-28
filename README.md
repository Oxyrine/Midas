# Midas

A family with gold loans at several lenders can often keep its gold for far less cash than it thinks. Enter your loans and Midas
finds the least you need to pay, gives you the question to ask each lender, reworks the plan after every answer and writes the
letters. The AI hears and speaks; plain Python does every sum.

In the sample family, fixing three loans one by one takes ₹31,500. Taken together they are over by only ₹500, and after the lenders
have answered, ₹9,499 is enough.

**Try it: https://midas-gold.onrender.com** (the first visit can take a minute while the free server wakes)

**The sample family is made up and its lenders are simulated. Midas contacts nobody, and its sums are not financial advice.**

Built for the Sarvam Year-End Hackathon, 25 to 29 December 2026. Track: Save More Money.

## With your own loans

1. Enter up to three loans: what you pledged (by value, or by weight and today's gold rate), what you owe and the cash you have. You can
   also describe a loan aloud, or take it from a photo of the lender's notice.
2. Midas shows what each loan lacks on its own, and what they lack together.
3. It gives you one question at a time, in Hindi or Tamil, to read out or play aloud, and finishes with one lender before the next.
4. You tell it what the lender said, by button, by typing or aloud. "I must ask my manager" never counts as a yes: that question waits
   until they have answered, and you can come back to it days later, because the plan is kept in your own browser.
5. You get a letter for each lender in ten languages, to copy, share or print. Names and loan numbers are filled in on your device.

## With the sample family

You answer for the lenders, so you can see how Midas copes with them.

1. Midas greets each lender in Hindi and asks one question at a time. You answer as the lender: aloud, by typing or with buttons.
2. It turns the reply into facts. A second model can block a yes that was not really one, and "I must ask my manager" never counts as a yes.
3. It repeats every rupee amount to the lender, and Meena accepts it before it enters the plan.
4. It explains each change to Meena in Tamil and waits for her yes. If she says no, it stops there.
5. At the end she gets a letter for each lender the plan depends on, and one asking for more time for any loan left short.

"Play their lender yourself" starts just before the last question. Invent a fee, refuse, or say you must ask, and watch the plan change.

## Sarvam products

| Product | What it does here | Where |
| --- | --- | --- |
| Saaras v4 | Turns a spoken answer into text, in Hindi, Tamil, English or a mix | [`api/main.py`](api/main.py), `hear()` |
| Sarvam 105B | Lists the facts in a lender's reply | [`sarvam/understand.py`](sarvam/understand.py) |
| Prism | Checks each yes, spots pressure to pay now, and can block an answer | [`sarvam/understand.py`](sarvam/understand.py) |
| Bulbul v4 Flash | Speaks Hindi or Tamil to lenders and Tamil to the family | [`api/main.py`](api/main.py), `audio()` |
| Sarvam Translate | Translates the fixed paragraphs of the letters into nine languages. We corrected the mistakes we found. Tamil is written by hand | [`sarvam/letter.py`](sarvam/letter.py) |
| Document AI | Reads a notice into the loan form | [`sarvam/intake.py`](sarvam/intake.py) |
| Dictate | Fills the loan form from a spoken description, without the numbers the speaker took back | [`sarvam/intake.py`](sarvam/intake.py) |

Every call goes through [`sarvam/client.py`](sarvam/client.py), which saves answers, records what each one cost and stops at a
credit limit. [docs/first-calls.md](docs/first-calls.md) lists what we learned from the first calls.

## How well it understands

On 40 typed lender lines, which also guided the work, it got 38 exactly right, 39 led to the same plan, and no wrong yes got
through. On 20 blind lines it got 17 exactly right, but one wrong yes got through. A check added afterwards blocks that one, and
it was tuned on the same kind of reply. We wrote all the lines ourselves. [docs/understanding.md](docs/understanding.md) has the
full scores, including the kind of reply it does worst on.

## What is simulated

- The sample family, its lenders and their answers. Midas never phones or contacts any lender: with your own loans, you do.
- "Confirmed in writing" is a button. With your own loans you also type the amount the lender wrote, and Midas checks it against the plan.
  Midas never sees the paper and sends nothing: you send the letters yourself.
- The example answers you can click use Sarvam's saved answers, so the demo goes the same way every time. Anything else you type or say
  goes to Sarvam live.
- With no API key, the demo runs on saved Sarvam answers and saved sound, and new wording opens the answer buttons.

## Known limits

- Conversation is in Tamil, Hindi and English only. Letters come in ten languages, always beside the English.
- Only the Tamil letters were checked by someone who speaks the language. We found and fixed mistakes in the other nine, such as an 85% limit
  that became "85% rupees", so expect more. The page marks them as machine translated.
- Speech has been tested with generated voices, not yet measured with people's.
- A yes that depends on a check first is sometimes blocked, and then needs a click.
- The server forgets a rescue after an hour without use, or when it restarts. Your own plan comes back from your browser, but not on another device.
- Three loans with three jewels each at most. Midas uses the limits for personal gold loans, so farm or business loans may differ.
- A visitor's words, recordings and notices go to Sarvam, and Document AI keeps files for 45 days. Leave out personal details.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and Node 24. No API key is needed.

```sh
git clone https://github.com/Oxyrine/Midas && cd Midas
uv sync
npm ci --prefix web
npm run build --prefix web
uv run uvicorn api.main:app --port 8000
```

Then open http://127.0.0.1:8000.

To use Sarvam itself, copy `.env.example` to `.env`, add your key, set `SARVAM_MODE=live`, and start it with
`uv run --env-file .env uvicorn api.main:app --port 8000`.

## Test it

```sh
uv run pytest -q
uv run python -m tests.stress 1000 1
```

The second command checks the planner against a separately written search on 1,000 made-up families.
