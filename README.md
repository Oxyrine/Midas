# Midas

Midas helps families understand which gold-loan moves are possible, what they cost, and what must be confirmed before acting. It
explains its calculations and revises the plan when a lender refuses.

Built for the Sarvam Year-End Hackathon, 25 to 29 December 2026. Track: Save More Money.

## Problem

When the price of gold falls, a gold loan can end up above the share of the gold's value that a lender may lend. The lender then asks for
cash, and if none comes, the gold can be auctioned. A family with loans at two or three lenders gets two or three such demands, and tends
to pay them one at a time.

Often one loan has gold to spare while another is short. Moving a bangle, closing a small loan or combining two can cost far less than
paying each demand. But each of those needs a lender's yes, lenders answer with "after checking" or "I must ask my manager", and one no
changes the whole sum.

In our made-up sample family, paying each loan on its own takes ₹31,500. Together the three loans are over by only ₹500, and once the
lenders have answered, ₹9,499 is enough if they confirm it in writing.

## Live demo

**https://midas-gold.onrender.com**

The server is on a free plan and sleeps when nobody visits, so the first load can take up to a minute.

**Every family, lender, notice and amount in the demo is made up, and the sample family's lenders are simulated. Midas contacts nobody, and
its sums are not financial advice.**

## User journey

**1. Enter your loans, or let Midas read the lender's notice.** Each box says where its figure came from, quotes the line it was read
from, and says "Needs review" when something looks off: a payment asked for but no balance, two dates, or a zero too many.

![The loan form after reading the sample notice. Under each box is the line of the notice it came from.](docs/images/notice.webp)

**2. Ask each lender one question at a time**, in that lender's language, read out or played aloud. You pick your own language too, and the answer
buttons and what Midas tells you come in it. Tell Midas what they said by button, by typing
or by voice. It shows what it understood, beside "That's wrong".

**3. See the plan, and what it hangs on.** A condition stays on the plan, on the loan and in the letter until the lender settles it in writing.
"Why this plan?" gives the reason it won, the next best plan, what could change it and what to check first. "How was this calculated?"
shows every sum.

![A plan that needs ₹10,500 now, with a pending condition: the manager must approve the bangle valuation.](docs/images/plan.webp)

**4. Look at a refusal before it happens.** "What if they say no?" puts the plan beside the one you'd be left with: loans covered, cash, jewel
moves, time, and who to ask next. It changes nothing.

![A preview of the necklace lender refusing. It needs ₹12,000 more, and the chain loan would join the bangle loan.](docs/images/whatif.webp)

**5. Get it in writing.** Each lender gets a letter that names the condition. Its reply counts only when it settles everything the
letter asked, and a different fee, value or number of days redoes the plan.

<img src="docs/images/letter.webp" width="620" alt="A letter in Tamil and English that asks whether the condition is met, and the form for the lender's written reply.">

**6. Come back days later.** The plan is kept in your own browser, with what is still open. Change a loan and Midas keeps the answers that
still hold and lists the ones to ask again.

New here? "Try a sample family" lets you play the lenders yourself, and "Play their lender yourself" starts just before the question that
matters most.

## Why Sarvam

Lenders and families here switch between Hindi, Tamil and English in one sentence, and say "twenty thousand four hundred" as often as 20,400.
Each product does one job:

| Product | What it does here | Where |
| --- | --- | --- |
| Document AI | Reads a notice into the loan form | [`sarvam/intake.py`](sarvam/intake.py) |
| Dictate | Fills in a loan described aloud, without the numbers the speaker took back | [`sarvam/intake.py`](sarvam/intake.py) |
| Saaras v4 | Turns a spoken answer into text, in ten languages, English or a mix | [`api/main.py`](api/main.py), `hear()` |
| Sarvam 105B | Lists the facts in a lender's reply | [`sarvam/understand.py`](sarvam/understand.py) |
| Prism | Checks each yes, spots pressure to pay now, and can block an answer | [`sarvam/understand.py`](sarvam/understand.py) |
| Bulbul v4 Flash | Speaks the questions, and the news for you, in ten languages and English | [`api/main.py`](api/main.py), `audio()` |
| Sarvam Translate | Translates the fixed paragraphs of the letters into nine languages. Tamil is written by hand | [`sarvam/letter.py`](sarvam/letter.py) |

Every call goes through [`sarvam/client.py`](sarvam/client.py), which saves answers, records what each one cost and stops at a credit limit.

## Architecture

The AI reads and speaks. Plain Python does every sum, and no figure reaches the plan until a person has accepted it.

```mermaid
flowchart TD
    N["Photo of a notice<br/>Document AI"] --> R
    V["A loan described aloud<br/>Dictate"] --> R
    M["Typed figures"] --> R
    R["Review: every box can be changed<br/>and says where it came from"] --> P
    P["Planner in plain Python<br/>tries every payment, move, closure and combination"] --> Q
    Q["The question whose no would hurt most<br/>Bulbul speaks it"] --> L
    L["The lender's answer<br/>button, text, or voice through Saaras"] --> U
    U["105B lists the facts<br/>code checks quotes and numbers<br/>Prism can block a yes"] --> A
    A["A person accepts each amount"] --> P
    P --> W["Plan, conditions and what-if"]
    W --> T["Letters in ten languages<br/>Sarvam Translate, Tamil by hand"]
    T --> C["The lender's written reply"] --> P
```

## Planning assumptions

- **Limits.** Midas uses the limits for personal (consumption) gold loans in the
  [RBI Directions of 2025](https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=12859): 85% of the gold's value when the borrower's total is
  up to ₹2.5 lakh, 80% up to ₹5 lakh and 75% above that. You can type your lender's own limit. Farm and business loans, and older loans, may differ.
- **Value.** Under those Directions a lender counts the gold only, without stones, at the lower of the 30-day average and the previous day's price. Your
  figure may be higher than theirs, so the plan shows the lowest value it can bear.
- **What nobody has said.** Until a lender answers, Midas assumes 14 working days to pay, 7 to return a jewel, 1 to test one, and that closing
  a loan costs what is owed. The plan lists each assumption it uses.
- **Order.** Of all plans within your cash, Midas prefers the one that protects must-keep gold, then the most gold, then needs the least cash,
  then moves the fewest jewels.
- **An estimate stays an estimate** until every yes it needs is in writing.

No gold-loan professional has checked these assumptions yet.

## Evaluation

Full tables, method and misses: [docs/evaluation.md](docs/evaluation.md). We wrote and labelled all the test material ourselves.

**What Sarvam adds.** The same 103 made-up lender replies, read three ways:

| Reader | Exactly right | Amounts exact | Refusals heard | Wrong yes used |
| --- | --- | --- | --- | --- |
| Keyword rules | 66 of 103 | 37 of 46 | 19 of 27 | 3 |
| Sarvam 105B alone | 80 of 103 | 41 of 46 | 25 of 27 | 8 |
| Midas: 105B, our checks and Prism | 86 of 103 | 46 of 46 | 27 of 27 | 0 |

The checks cost something: Midas asked for a button press 10 times, and two of those replies were a real "yes, if". It also still loses
the condition in one Hindi reply. The evaluation shows that failure step by step, and how a visitor corrects it.

**Reading notices.** On twelve made-up notices, one in Hindi and one like a dim, tilted photo, all 60 figures were read correctly, and each of the
five with something odd in it was flagged for review. We drew them on a computer, so real, creased or handwritten notices will do worse.

**Does Midas decide better?** The same 1,000 made-up families, given to three methods:

| | Pay each alone | Simple sharing | Midas |
| --- | --- | --- | --- |
| Every loan covered | 28% | 33% | 49% |
| Median cash, where all three cover every loan | ₹10,423 | ₹9,548 | ₹6,372 |
| Average jewel moves | 0.00 | 0.07 | 0.50 |
| Plans that break if a new lender values the jewel 5% lower | 0% | 1% | 9% |

Midas tries every option, so winning is expected. In 64% of families it does no better than simply paying, and where it does, it needs more
moves, more lenders and more care over the gold's value.

## Run locally

Needs [uv](https://docs.astral.sh/uv/) and Node 24. No API key is needed: without one, Midas runs on saved Sarvam answers, and
anything new opens the answer buttons.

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

## Tests

```sh
uv run pytest -q                                    # the rules, the sums, the API
uv run --group browser playwright install chromium  # once
uv run --group browser pytest -q tests/browser      # the page in a real browser
uv run python -m tests.stress 1000 1                # the planner against a second, separately written search
```

On 28 December 2026, all 435 tests passed. They cover:

| Area | What is checked |
| --- | --- |
| Sums | One to three loans, no cash, exactly enough cash, no possible plan, rounding, limits at their edges. On random families, the explanation always adds up to the cash shown |
| Answers | A vague reply never becomes a yes, a refusal removes what depended on it, an unaccepted number is never used |
| What-if | The preview equals what happens when that no is recorded, and leaves the plan untouched |
| Written replies | A different fee redoes the plan, and an open condition can't be confirmed by accident |
| The page | Notice import, corrections, copied letter, refresh, a changed loan, keyboard only, and 360, 390 and 768 pixels wide |
| Recovery | One run in which the lender pushes for money, Midas mishears, Sarvam can't be reached, the server restarts and a lender refuses |

## Languages

| | Tamil | Hindi | English | Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia |
| --- | --- | --- | --- | --- |
| Questions to your lender, spoken and shown | Yes | Yes | Yes | Yes |
| What Midas tells you, and the answer screen | Yes | Yes | Yes | Yes |
| Understands a lender's reply | Yes | Yes | Yes | Yes, less tested |
| The loan form and the reasons for a plan | No | No | Yes | No |
| Letters | Written by hand | Machine translated | Yes | Machine translated |

With your own loans you pick one language for yourself and one for each lender. The sample family stays in Tamil and Hindi.

A Tamil speaker checked the Tamil letters and news. The wording in the other languages was drafted by AI and translated back to English to check its meaning.
**No speaker of those languages has read it**, so the English stays under everything Midas asks or tells you. The machine test, with its misses, is
[here](docs/evaluation.md#eight-more-languages). We fixed the mistakes we found in the other nine, but no speaker of those languages has checked
them, and the page says they are machine translated.

## Privacy and data handling

- Midas needs amounts and the kind of jewel. It asks for no name, phone number, loan number, OTP or payment.
- What you type or say as an answer, the lines it reads aloud and photos of notices go to Sarvam. Document AI keeps files for 45 days.
- The server keeps a rescue in memory for up to an hour. Your own plan stays in your browser until you delete it.
- Names and loan numbers for the letters are filled in on your device and never sent.

The [privacy page](https://midas-gold.onrender.com/privacy/) says this in full.

## Limitations

- Nobody outside the team has tested Midas with real loans, and no real lender has seen a letter.
- "Confirmed in writing" is what you tell Midas. It never sees the paper.
- Speech was [measured](docs/evaluation.md#hearing-hindi-tamil-and-noise) with generated voices, not people's. With other people talking as loudly as the lender,
  four of 11 Tamil answers were misread, and one lost its condition.
- Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi and Odia were tested on eight easy, made-up answers each, in clean generated voices.
- A yes that depends on a check first is sometimes blocked, and then needs a press.
- Three loans with three jewels each at most.
- Your plan comes back only in the browser you used.
- Midas can't know whether a lender will agree. It helps you ask, and shows what a no would cost.
