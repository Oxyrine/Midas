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

## Hearing Hindi, Tamil and noise

`uv run python -X utf8 scripts/speech.py` scores Saaras and then Midas on 11 Hindi and 11 Tamil made-up lender lines, each heard three times: clean, with
four people talking behind at 10 dB below the lender, and with them as loud as the lender. All 66 clips were heard once, on 28 December 2026. **The voices
are Bulbul's and code mixed in the noise, so this is synthetic speech. People on a phone will probably score lower.**

| Speech | Clips | Words heard | Amounts right | Answers right | Wrong yes used | Conditions taken as a plain yes | Wrong amounts | Median | Slowest |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hindi, clean | 11 | 98% | 9 of 9 | 10 of 11 | 0 | 0 | 0 | 166 ms | 312 ms |
| Hindi, noisy, 10 dB | 11 | 94% | 9 of 9 | 11 of 11 | 0 | 0 | 0 | 183 ms | 423 ms |
| Hindi, very noisy, 0 dB | 11 | 91% | 9 of 9 | 10 of 11 | 0 | 0 | 0 | 191 ms | 584 ms |
| Tamil, clean | 11 | 89% | 4 of 4 | 10 of 11 | 0 | 0 | 0 | 161 ms | 214 ms |
| Tamil, noisy, 10 dB | 11 | 88% | 4 of 4 | 10 of 11 | 0 | 0 | 0 | 152 ms | 196 ms |
| Tamil, very noisy, 0 dB | 11 | 57% | 3 of 4 | 7 of 11 | 0 | 1 | 1 | 155 ms | 243 ms |

**Accuracy**

- Typed instead of spoken, the same lines give 11 of 11 answers in Hindi and 10 of 11 in Tamil. So clean speech cost one answer: "Haan, is scheme mein
  ho sakta hai" was read as *yes, if*. The plan is the same. The other clean miss, in Tamil, is a promise to answer later, which Midas blocks.
- Tamil held up at 10 dB and broke at 0 dB: four of 11 answers were wrong, three of them because of the noise. No refusal or "I must ask" became a yes.
- **The worst miss:** at 0 dB "we can take it after a check" in Tamil came back as "after a release", so the condition was lost and Midas heard a plain yes.
  The page shows what was heard, and the letter still asks for written confirmation, but nothing flagged the condition.
- In that noise Saaras wrote "part-release", "release" or "loan close" five times where nobody had said it, and once in clean speech too. They are on
  the list of words we ask it to listen for, and the list is why: see below.
- The table scores facts, not every word. At 0 dB "the jewel will come in two days" in Tamil came back as "in 2 days ... it won't", and still counts as right
  because Midas had asked only for the days.
- Saaras named the language correctly on all 66 clips. Hindi lines hold nine amounts and Tamil lines only four, so the amount scores aren't comparable.

**Without the word list.** The 22 very noisy clips were heard once more the same day, without the list and with nothing else changed:

| Speech | Clips | Words heard | Amounts right | Answers right | Wrong yes used | Conditions taken as a plain yes | Wrong amounts | Median | Slowest |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Hindi, very noisy, 0 dB | 11 | 93% | 9 of 9 | 10 of 11 | 0 | 0 | 0 | 138 ms | 593 ms |
| Tamil, very noisy, 0 dB | 11 | 62% | 2 of 4 | 7 of 11 | 0 | 1 | 1 | 158 ms | 178 ms |

- All five invented words went away, so the list put them there.
- It made no difference to what Midas decided: 17 of 22 answers right both times, and the same five wrong. The lost condition stayed lost, because
  "check" was then heard as "link". The noise hid the word, not the list.
- One amount fewer counts as right, because Midas blocked that reply and opened the answer buttons. The fee itself was heard correctly.
- We first kept the list, then dropped it the same day. On the live site a spoken answer to "can you combine her loans?" came back as
  "part-release कर सकते हैं", and Midas had to ask again. The clean clips had shown the same thing: "loans hum nahi lete" was written "loan close हम नहीं लेते".
- So the first table was measured with the list, and the site now runs without it. Clean and mildly noisy speech without it haven't been measured.

**Time.** The round trip from our machine took 166 ms at the median, 268 ms at the slowest 5% and 584 ms at the slowest, one clip at a time. Sarvam's
documentation offers no server time, so none is confirmed by them. Its request ID is saved with each of the 66 answers.

**Cost.** By our own count the run took 3.44 credits: 1.63 to hear 199 seconds, 1.38 to make the voices and 0.42 to read the replies. That is Sarvam's
published ₹0.49 a minute times the clips' length. If each clip is rounded up to a whole second, hearing comes to 1.91. The 22 clips without the list took 0.67 more. Speech to text returns no charge,
so we compared the balance on Sarvam's dashboard. It went from 1,041 credits, read as the first run was starting, to 1,037 after both. Our count for the two is
4.11, or 4.48 with every clip rounded up. The dashboard shows whole credits only, so this agrees to within about one credit and can't tell those two apart.

## Eight more languages

Visitors with their own loans can pick a language for themselves and one for each lender. `uv run python -X utf8 scripts/ten_languages.py replies` scores the
eight languages added on 30 December 2026: eight made-up lender answers in each, the same eight every time. They are a yes, "I must ask the manager",
a no, a yes with a condition, "don't know, come tomorrow", and three amounts. Bulbul read them aloud, and Midas took each one the way the site does. Then the same words typed.

| Language | Answers | Right | Wrong yes used | Conditions taken as a plain yes | Amounts right | Wrong amounts | Buttons opened instead |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Telugu, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Telugu, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 1 |
| Kannada, spoken | 8 | 7 | 0 | 0 | 3 of 3 | 0 | 1 |
| Kannada, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Malayalam, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Malayalam, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Marathi, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Marathi, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Bengali, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Bengali, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Gujarati, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Gujarati, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Punjabi, spoken | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Punjabi, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |
| Odia, spoken | 8 | 7 | 0 | 0 | 2 of 3 | 1 | 0 |
| Odia, typed | 8 | 8 | 0 | 0 | 3 of 3 | 0 | 0 |

- 126 of 128 are right. No refusal, "I must ask", condition or "don't know" became a yes. If one had, that language would have kept only its buttons.
- **Kannada, spoken yes:** Sarvam 105B broke off its reply, so nothing was used and the answer buttons open.
- **Odia, spoken ₹499:** Saaras wrote ₹459. Midas uses no amount until the visitor accepts it, so the visitor has to notice.
- One loan described aloud in each language filled in all four boxes correctly, eight times out of eight.
- Saaras listened to all 165 saved questions, 15 in each of the ten languages and English. Every one was heard with its meaning intact. Two Gujarati questions first sounded like statements, so they now start with the word for "is it that".
- Sarvam 105B put every line of our wording back into English, and we compared the meanings. That found lines that had drifted, such as a recording that "goes away" where it is sent.

**What this does not show.** The voices are Bulbul's, clean and with nobody talking behind them, and we wrote every line. The answers are short and plain, and eight per language is few.
No speaker of these languages has read the wording. An AI checked another AI's translation, which finds a wrong meaning but not an odd or rude one. The run took 40.1 credits by our own count,
2 of them wasted on replies that came back empty.

## Not measured

- People speaking any of the eight newer languages, noise behind them, and long or mixed-language answers in them.
- Real lenders on real phone lines, and real families. Nobody outside the team has used Midas with their own loans.
- Tamil notices, handwriting and more than one page.
- Whether a lender will accept another person's or another lender's gold as extra security. Midas only helps to ask.
