"""What the browser may send. Anything else is refused before it reaches the call."""
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from engine.planner import band, gold_value, loan

Rupees = Annotated[int, Field(strict=True, ge=0, le=10_000_000)]  # up to ₹1 crore; the planner counts on sums below 10**9
Value = Annotated[int, Field(strict=True, ge=1, le=10_000_000)]
DAYS = 14  # working days left, when nobody knows
CONDITION = 200  # letters of a lender's condition
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


Condition = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=CONDITION)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


TURN_ID = r"^[\w-]{8,64}$"


class Change(Strict):
    """turn_id: one per click, so a repeat changes nothing. step: the state the person was looking at."""
    turn_id: Annotated[str, StringConstraints(pattern=TURN_ID)]
    step: Annotated[int, Field(strict=True, ge=0)]


class Go(Change):
    yes: bool = True


class Text(Change):
    text: Words


class Answer(Change):
    answer: Literal["yes", "yes_if", "needs_approval", "no", "unclear"] | None = None
    amount: Rupees | None = None
    condition: Condition | None = None  # what a "yes_if" hangs on, when the person knows


class Decision(Change):
    accept: bool = False
    amount: Rupees | None = None


class Written(Change):
    loan: Annotated[str, StringConstraints(max_length=10)]
    what: Annotated[str, StringConstraints(max_length=80)]
    # what the lender wrote. Call.paper() says which of these a paper has to settle
    amount: Rupees | None = None
    days: Annotated[int, Field(strict=True, ge=0, le=365)] | None = None
    value: Value | None = None
    names_jewel: bool = False
    condition_met: bool = False
    refused: bool = False


Language = Literal["en-IN", "ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN", "mr-IN", "bn-IN", "gu-IN", "pa-IN", "od-IN"]  # what Midas talks in
LetterLanguage = Literal["ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN", "mr-IN", "bn-IN", "gu-IN", "pa-IN", "od-IN"]


class LetterAsk(Strict):
    loan: Literal["A", "B", "C"]
    language: LetterLanguage = "ta-IN"


class Jewel(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    value: Value | None = None
    grams: Annotated[float, Field(gt=0, le=1_000, allow_inf_nan=False)] | None = None  # instead of a value; the form then sends a gold rate
    must_keep: bool = False


class Loan(Strict):
    owed: Value
    jewels: Annotated[list[Jewel], Field(min_length=1, max_length=3)]
    # None in either: the person does not know, so Midas assumes one and says so
    deadline: Annotated[int, Field(strict=True, ge=0, le=365)] | None = None  # working days from today
    limit: Annotated[int, Field(strict=True, ge=1, le=85)] | None = None
    ask_in: Language | None = None  # what its lender speaks. None in a plan kept before each lender had its own

    @field_validator("jewels")
    @classmethod
    def names_differ(cls, jewels):
        if len({j.name.casefold() for j in jewels}) != len(jewels):
            raise ValueError("two jewels in one loan have the same name")
        return jewels


Lender = Literal["A", "B", "C"]
Question = Literal["joins", "takes", "frees"]
Number = Literal["payoff", "release_fee", "join_fee", "release_days", "intake_days"]


class Family(Strict):
    cash: Rupees
    loans: Annotated[list[Loan], Field(min_length=1, max_length=3)]
    ask_in: Language = "hi-IN"  # for a loan that does not say
    language: Language = "en-IN"  # what the visitor reads and hears
    rate: Annotated[int, Field(strict=True, ge=1, le=100_000)] | None = None  # rupees for a gram of gold today

    @model_validator(mode="after")
    def every_jewel_has_a_value(self):
        for j in (j for x in self.loans for j in x.jewels):
            if (j.value is None) == (j.grams is None) or (j.grams is not None and self.rate is None):
                raise ValueError("each jewel needs its value, or its weight and the gold rate")
            if j.grams is not None:
                j.value = gold_value(Decimal(str(j.grams)), self.rate)
                if not 1 <= j.value <= 10_000_000:
                    raise ValueError("that weight and rate make no sense together")
        return self

    def for_engine(self):
        usual = band(sum(x.owed for x in self.loans))
        return {i: loan(x.owed, {j.name: (j.value, j.must_keep) for j in x.jewels}, limit=x.limit or usual,
                        deadline=DAYS if x.deadline is None else x.deadline) for i, x in zip("ABC", self.loans)}

    def languages(self):
        """{loan: what its lender speaks}"""
        return {i: x.ask_in or self.ask_in for i, x in zip("ABC", self.loans)}

    def assumed(self):
        """{(loan, "limit" or "deadline")}: what for_engine() filled in, because nobody typed it."""
        return {(i, what) for i, x in zip("ABC", self.loans) for what in ("limit", "deadline") if getattr(x, what) is None}


class Household(Family, Change):
    own: bool = False  # the visitor's own loans, not the sample family's


class Ask(Change):
    loan: Lender
    topic: Question | Number


class WhatIf(Strict):
    loan: Lender
    topic: Question


class SavedAnswer(Strict):
    loan: Lender
    topic: Question
    label: Literal["yes", "yes_if", "needs_approval", "no", "unclear"]
    condition: Condition | None = None


class SavedNumber(Strict):
    loan: Lender
    topic: Number
    amount: Rupees


class SavedWritten(Strict):
    loan: Lender
    what: Annotated[str, StringConstraints(max_length=80)]


class Saved(Family):
    """A plan the browser kept. It could say anything, so the engine hears every answer in it again."""
    answers: Annotated[list[SavedAnswer], Field(max_length=9)] = []
    numbers: Annotated[list[SavedNumber], Field(max_length=15)] = []
    written: Annotated[list[SavedWritten], Field(max_length=20)] = []

    @model_validator(mode="after")
    def about_these_loans(self):
        if any(x.loan not in "ABC"[:len(self.loans)] for x in [*self.answers, *self.numbers, *self.written]):
            raise ValueError("an answer about a loan that is not there")
        return self


class Start(Strict):
    start: Literal["meena", "judge"] = "meena"
    saved: Saved | None = None
