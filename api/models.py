"""What the browser may send. Anything else is refused before it reaches the call."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from engine.planner import band, loan

Rupees = Annotated[int, Field(strict=True, ge=0, le=10_000_000)]  # up to ₹1 crore; the planner counts on sums below 10**9
Value = Annotated[int, Field(strict=True, ge=1, le=10_000_000)]
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Start(Strict):
    start: Literal["meena", "judge"] = "meena"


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


class Decision(Change):
    accept: bool = False
    amount: Rupees | None = None


class Written(Change):
    loan: Annotated[str, StringConstraints(max_length=10)]
    what: Annotated[str, StringConstraints(max_length=80)]


LetterLanguage = Literal["ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN", "mr-IN", "bn-IN", "gu-IN", "pa-IN", "od-IN"]


class LetterAsk(Strict):
    loan: Literal["A", "B", "C"]
    language: LetterLanguage = "ta-IN"


class Jewel(Strict):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]
    value: Value
    must_keep: bool = False


class Loan(Strict):
    owed: Value
    jewels: Annotated[list[Jewel], Field(min_length=1, max_length=3)]
    deadline: Annotated[int, Field(strict=True, ge=0, le=365)]  # working days from today
    limit: Annotated[int, Field(strict=True, ge=1, le=85)] | None = None

    @field_validator("jewels")
    @classmethod
    def names_differ(cls, jewels):
        if len({j.name.casefold() for j in jewels}) != len(jewels):
            raise ValueError("two jewels in one loan have the same name")
        return jewels


class Household(Change):
    cash: Rupees
    loans: Annotated[list[Loan], Field(min_length=1, max_length=3)]

    def for_engine(self):
        usual = band(sum(x.owed for x in self.loans))
        return {i: loan(x.owed, {j.name: (j.value, j.must_keep) for j in x.jewels}, limit=x.limit or usual, deadline=x.deadline)
                for i, x in zip("ABC", self.loans)}
