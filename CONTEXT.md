# Midas

Midas helps a family with several gold loans find the cheapest way to keep its gold, by asking each lender what it will allow.

## Language

### The conversation

**Rescue**:
One family's whole effort across all its lenders, from the opening sums to the final plan. It holds one call per lender.
_Avoid_: Session, conversation, case

**Call**:
Midas talking to one lender, with the family on the line. Lenders never hear each other's calls.
_Avoid_: Rescue (for a single lender), conference

**Family**:
The people whose gold is pledged. Meena speaks for them and makes every decision.
_Avoid_: Customer, user, borrower

**Own loans**:
A visitor's loans, not the sample family's. The visitor asks each lender and tells Midas the answer, so nobody is simulated, there is no
read-back or pause, and the plan is kept in their browser.
_Avoid_: Real loans, live mode

**Sample family**:
Meena's made-up family with its three loans, for trying Midas out. The visitor answers for the lenders.
_Avoid_: Demo (on screen)

**Lender**:
Whoever holds the gold for one loan. People know it by the jewel it holds ("the bangle lender"), or by its place when two hold the same kind.
Never by a letter: A, B and C exist only in code. The sample family's lenders are simulated.
_Avoid_: Bank, branch, agent

**Pause**:
The moment a lender is on hold while Midas explains to Meena in Tamil and waits for her yes.

**Play the lender**:
A visitor answers as the sample family's bangle lender, starting just before Midas asks it for the second time.
_Avoid_: Judge mode (on screen)

### What a lender says

**Answer**:
A lender's position on one question: yes, yes if, needs approval, no or unclear.

**Open answer**:
Needs approval or unclear. It counts as no until settled, and gets one follow-up.
_Avoid_: Maybe, soft yes

**Condition**:
What a "yes if" hangs on, in the lender's words. The plan may count on that yes, but it stays an estimate until the lender gives a plain yes or confirms in writing. On screen it is awaiting details, pending, awaiting writing, confirmed or refused.

**Aside**:
A reply that is not an answer, such as "who is this?". Midas replies in one fixed line and asks the same question again.
_Avoid_: Unclear (that is an answer, and it is written down)

**Read-back**:
Midas repeating a rupee amount to the lender, in words and digit by digit, to check that it heard correctly.
_Avoid_: Confirmation

**Accept**:
Meena agreeing that an amount may be used in the plan. It follows the read-back and does not replace it.
_Avoid_: Confirm, approve

**Written confirmation**:
A lender putting in writing something the plan depends on. A spoken answer changes the plan; only a written one confirms it.

**Letter**:
A draft the family sends to a lender to ask for a written confirmation. Midas never sends it.

### Gold and money

**Limit**:
The most a loan may be, as a share of its gold's value.
_Avoid_: LTV (on screen)

**Short / Room**:
How far a loan is over its limit, or how much more it could carry under it.

**Closing amount**:
What it takes to end a loan today.
_Avoid_: Payoff (on screen)

**Release**:
A lender returning one jewel while its loan stays open.
_Avoid_: Closing the loan, which returns every jewel

**Combine**:
One lender taking over the family's other loans.
_Avoid_: Merge, transfer

**Must-keep jewel**:
A jewel the family will not risk. It never moves between lenders.

### The plan

**Plan**:
The cheapest set of payments and jewel moves that the answers so far allow.
_Avoid_: Offer, solution

**Cash now**:
What the family must pay today for the plan to work.

**Estimate**:
A plan that still lacks a written confirmation.

**Assumption**:
A figure nobody has given, such as 14 working days to pay. Midas uses its own and lists it on the plan.
_Avoid_: Default (on screen)

**What if**:
A preview of the plan after one lender's no. It changes nothing; recording a real refusal is a separate step.
_Avoid_: Scenario, simulation

**Next best**:
The best plan Midas could make without one of the things this plan relies on.

**Ready to start**:
A plan whose every needed yes is in writing. It is never called safe, approved or guaranteed.
