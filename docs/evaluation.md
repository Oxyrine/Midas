# How well Midas works, measured

Written on 28 December 2026. Every family, lender, reply and notice here is made up, and the authors wrote and labelled all of them.
Nothing on this page is about real borrowers or real lenders. No gold-loan professional has checked the assumptions yet.

`tests/test_evaluation.py` runs both scripts again and fails if a table on this page no longer matches.

## What Sarvam adds

`uv run python -X utf8 scripts/score.py` reads the same 103 made-up lender replies in three ways, on saved Sarvam answers, so it is
free and needs no key.

- **rules**: keyword rules in Hindi, Tamil and English, written once before their score was seen and not changed since.
- **105B**: Sarvam 105B's own answer, taken as it comes.
- **Midas**: 105B, then our checks in plain code, then Prism.

| Reader | Exactly right | Amounts exact | Wrong or invented amounts | Conditions heard | Conditions taken as a plain yes | Refusals heard | "I must ask" heard | Wrong yes used | Buttons opened instead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rules | 66 of 103 | 37 of 46 | 7 | 11 of 15 | 0 | 19 of 27 | 12 of 20 | 3 | 0 |
| 105B | 80 of 103 | 41 of 46 | 0 | 14 of 15 | 1 | 25 of 27 | 12 of 20 | 8 | 0 |
| Midas | 86 of 103 | 46 of 46 | 0 | 12 of 15 | 1 | 27 of 27 | 12 of 20 | 0 | 10 |

**What this shows**

- 105B alone took 8 replies as a yes that were not one, such as "First we have to see the jewel, only then can we say". A wrong yes
  would send a family to move gold on a promise nobody made. With the checks and Prism, none got through.
- Every amount was read exactly, against 41 of 46 for 105B alone. The five it missed were left out, not misread.
- The price is caution. Midas opened the answer buttons 10 times. Seven of those replies were "we'll check, then tell you" and one
  pushed for money, so stopping was right. Two were a real *yes, if* that 105B alone had heard correctly.
- One condition was lost by both. It is the failure described below.

| Set | Replies | rules: right, wrong yes | 105B: right, wrong yes | Midas: right, wrong yes |
| --- | --- | --- | --- | --- |
| lender (guided the work) | 40 | 26, 2 | 36, 0 | 38, 0 |
| heard (guided the work) | 14 | 9, 0 | 13, 0 | 13, 0 |
| fresh (guided the work) | 16 | 13, 0 | 11, 1 | 14, 0 |
| blind (blind on its first run) | 20 | 10, 1 | 14, 1 | 17, 0 |
| check_first (written to study one mistake) | 13 | 8, 0 | 6, 6 | 4, 0 |

The first three sets shaped the code. The "blind" lines were scored once before the code changed: then it got 15 right with one wrong yes.
The last set was written to study that mistake, so its zero says little about new replies.

| Language | Replies | rules: right, wrong yes | 105B: right, wrong yes | Midas: right, wrong yes |
| --- | --- | --- | --- | --- |
| English | 24 | 13, 0 | 20, 2 | 22, 0 |
| Hindi | 29 | 21, 0 | 20, 2 | 22, 0 |
| Hindi in Roman letters | 35 | 19, 3 | 27, 2 | 30, 0 |
| Tamil | 15 | 13, 0 | 13, 2 | 12, 0 |

Tamil is the weakest: 105B alone read 13 of 15 exactly and Midas 12, because Midas blocked two replies that only promised an answer
and one real *yes, if*. Fifteen lines are too few to say more.

Of 30 casual replies with no yes in them ("who gave you my number"), none of the three took one as a yes.

**Time.** From our own record of every paid call: 105B took 0.21 seconds at the median and 0.70 at the slowest 5%, Prism 0.07 and
0.12, speech to text 0.22 and 0.68, speech 0.54 and 1.43, translation 0.86 and 1.35. A notice took 5.3 seconds at the median and 10.3 at the slowest, over 13 notices.

### One failure, in full

| Step | What happened |
| --- | --- |
| The lender said | "हाँ, valuation के बाद bangle दे देंगे।" (Yes, we will give the bangle after a valuation.) |
| It should be | *Yes, with a condition*: the valuation comes first |
| 105B heard | A plain *yes* |
| Prism heard | *Yes, with a condition*, at 0.81 |
| Midas used | The plain *yes*, because Prism may only block a yes, not change it |
| What it costs | The plan is the same, but the letter doesn't ask whether the condition is met |

**Why it isn't fixed.** Letting Prism change the answer would mend this line and break five others. Prism also calls "Yes, but the fee is
₹1,999" conditional, at 0.92.

**How a visitor gets out of it.** Beside the next question the page says "Midas understood free a jewel: yes", with a button, "That's wrong". It
takes the answer back and asks again, and "Yes, with a condition" is one of the buttons. The condition then stays on the plan and in the
letter until the lender settles it in writing. `test_the_recovery_demo` in `tests/browser/` plays exactly this.

## Does Midas decide better?

`uv run python -X utf8 scripts/baseline.py` gives the same families, cash and lender answers to three methods. No AI is involved.

- **Pay each alone**: loans with must-keep gold first, then the smallest shortfall.
- **Simple sharing**: move spare gold to the shortest loan, one best-fitting jewel at a time, then pay the rest. It keeps to
  refusals, fees and deadlines, but it never closes or combines a loan.
- **Midas**: tries every option.

Midas searches everything the other two can do, so it can't lose on its own ranking. The useful question is by how much it wins, and what
that costs.

| 1000 made-up families | Pay each alone | Simple sharing | Midas |
| --- | --- | --- | --- |
| Every loan covered | 28% | 33% | 49% |
| Loans left short, in all | 753 | 702 | 534 |
| Must-keep jewels on a loan left short | 287 | 266 | 231 |
| Median cash, in the 276 families all three cover fully | ₹10,423 | ₹9,548 | ₹6,372 |
| Average jewel moves | 0.00 | 0.07 | 0.50 |
| Average lenders whose yes or closing amount it needs | 0.00 | 0.15 | 0.45 |
| Plans that break if a new lender values the jewel 5% lower | 0% | 1% | 9% |

| Where Midas is no better, or worse | Families |
| --- | --- |
| Same result as paying each alone | 640 |
| Same result as simple sharing, but better than paying each alone | 70 |
| Not every loan covered by any method | 508 |
| Asks more lenders than simple sharing | 268 |
| Moves more jewels than simple sharing | 271 |
| Spends more cash than simple sharing, because it protects more gold | 130 |
| Leaves more loans short than simple sharing, because it puts must-keep gold and the larger amount of gold first | 0 |
| Would break at a value 5% lower where simple sharing would not | 80 |

Midas covers more loans than both other methods in 167 of 1000 families.

**What this shows**

- In 64% of families Midas ends where simply paying does. It helps where one loan has gold to spare.
- When it helps, it needs more from people: more lenders to ask, and about one jewel move for every two families.
- Its plans are tighter. 9% would break if the new lender valued the jewel 5% lower, against 1% for simple sharing. That's why the plan shows
  the lowest value it can bear, and why the lender's written value replans it.
- In half the families no method covers every loan with the cash there is. Midas then says which loan stays short.
- Two more runs, with seeds 12 and 13, gave 49% and 47% of families fully covered, and 9% and 10% of plans that would break.
- No method ever misses a deadline here, because all three refuse a move that would be late.

## Reading notices

`uv run python -X utf8 scripts/notices.py` scores Document AI and our checks on twelve made-up notices in `data/notices/`. The expected
figures were written down before any was read, and each notice was read once, on 28 December 2026. Five boxes are scored on each: the gold's value, what
is owed, the payment asked for, the days and the limit. A box that the notice says nothing about must stay empty.

| Notice | What is hard about it | Right | Left empty | Wrong | Asks for the right review |
| --- | --- | --- | --- | --- | --- |
| plain | nothing | 5 | 0 | 0 | yes |
| letter | running text, no table | 5 | 0 | 0 | yes |
| no_balance | asks for a payment and never says what is owed | 5 | 0 | 0 | yes |
| two_dates | two dates and no number of days | 5 | 0 | 0 | yes |
| extra_zero | a zero too many in the gold's value | 5 | 0 | 0 | yes |
| two_periods | one time to pay and another to the auction | 5 | 0 | 0 | yes |
| hindi | in Hindi | 5 | 0 | 0 | yes |
| photo | a tilted, dim, slightly blurred photo | 5 | 0 | 0 | yes |
| two_jewels | two jewels, each with a value, and a total | 5 | 0 | 0 | yes |
| words | amounts written with /- and again in words | 5 | 0 | 0 | yes |
| calendar_days | days, not working days, and a 75% limit | 5 | 0 | 0 | yes |
| breakdown | principal, interest and charges before the total | 5 | 0 | 0 | yes |

In all: 60 of 60 figures right, 0 left empty, 0 wrong.

**What this shows, and what it doesn't**

- Midas flagged the missing balance, the two dates, the extra zero, the two time limits and the "20 days" that weren't working days. It raised
  no false alarm on the other seven.
- The extra zero was read exactly as printed. Midas doesn't correct a notice, it only asks for another look.
- This is an easy test. We drew the notices on a computer, eleven of them clean and one made to look like a dim, tilted photo. Creased paper, stamps,
  handwriting, carbon copies and real lenders' layouts will do worse, and we haven't measured by how much.

## Not measured

- Real lenders on real phone lines, and real families. Nobody outside the team has used Midas with their own loans.
- Tamil notices, handwriting and more than one page.
- Whether a lender will accept another person's or another lender's gold as extra security. Midas only helps to ask.
