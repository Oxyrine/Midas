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

**Lender**:
Whoever holds the gold for one loan. In Midas every lender is simulated.
_Avoid_: Bank, branch, agent

**Pause**:
The moment a lender is on hold while Midas explains to Meena in Tamil and waits for her yes.

**Play the lender**:
A visitor answers as lender C, starting just before Midas asks C for the second time.
_Avoid_: Judge mode (on screen)

### What a lender says

**Answer**:
A lender's position on one question: yes, yes if, needs approval, no or unclear.

**Open answer**:
Needs approval or unclear. It counts as no until settled, and gets one follow-up.
_Avoid_: Maybe, soft yes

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

**Ready to start**:
A plan whose every needed yes is in writing. It is never called safe, approved or guaranteed.
