import json
from pathlib import Path

import pytest

from sarvam.client import Sarvam
from sarvam.understand import plain_fact, understand, yes_or_no

OPEN = {"needs_approval", "unclear"}
PROMPT_EXAMPLES = {5, 7, 11}
PUSHY = {"lender_lines": {39}, "heard_lines": set(), "fresh_lines": {16}, "blind_lines": {18}, "check_first_lines": set()}
EFFECT = {"yes_if": "yes", "unclear": "needs_approval"}  # answers the planner treats alike


class Fake:
    """Answers like the client: 105B gives `facts`, Prism gives the same odds of a yes to every question."""
    def __init__(self, facts, yes=0.9, number=("none", 0.9), pushing=0.1, more=(), no=0.0, kind=None, later=(0.1, 0.1)):
        self.replies, self.yes, self.number, self.pushing, self.asked = [facts, more], yes, number, pushing, []
        self.no, self.kind, self.sent, self.later = no, kind, [], later

    def chat(self, messages, schema, **_):
        self.sent.append(json.loads(messages[-1]["content"]))
        if isinstance(self.replies[0], Exception):
            raise self.replies[0]
        return {"facts": [dict(zip(("topic", "answer", "amount", "quote"), f)) for f in self.replies.pop(0)]}

    def decide(self, state, questions):
        self.asked.append((state, questions))
        if isinstance(self.yes, Exception):
            raise self.yes
        odds = {"yes": self.yes / 2, "yes_if": self.yes / 2, "needs_approval": 1 - self.yes, "no": self.no, "unclear": 0.0}
        kind, p = self.number
        whole = {"money": {"pushing": self.pushing}, "promise": {"reply": self.later[0]}, "known": {"unknown": self.later[1]}}
        sort = {"choice": self.kind, "confidence": 0.1, "probabilities": {self.kind: 0.9}}
        return {q: {"choice": "?", "confidence": 0.1, "probabilities": whole[q]} if q in whole else sort if self.kind and q in ("frees", "takes") else {"choice": kind, "confidence": 0.1, "probabilities": {kind: p}} if q.isdigit() else
                {"choice": "yes", "confidence": 0.1, "probabilities": odds} for q in questions}


def facts(said, *found, question="frees", **prism):
    return understand(Fake(found, **prism), question, said)


def test_no_number_becomes_none():
    assert facts("Manager se poochna hoga", ("frees", "needs_approval", -1, "Manager se poochna hoga")) == (
        [{"topic": "frees", "answer": "needs_approval", "amount": None, "quote": "Manager se poochna hoga"}], True)


@pytest.mark.parametrize("quote, kept", [
    ("fee four ninety nine", True), ("FEE,  four ninety-nine rupees", True), ("Fee four ninety-99 rupees.", True),
    ("no charge at all", False), ("manager ne haan bola", False), ("", False)])
def test_quote_must_be_in_the_transcript(quote, kept):
    found, _ = facts("Haan. Fee four ninety-nine rupees.", ("release_fee", "info", 499, quote))
    assert bool(found) is kept


def test_quote_shown_is_the_lenders_own_words():
    said = "மொத்தம் இருபதாயிரத்து நானூறு ரூபாய்."
    found, _ = facts(said, ("payoff", "info", 20400, "மொத்தம் இருபதாயிரத்து நான்கூறு ரூபாய்."), question="payoff")
    assert found[0]["quote"] == said
    found, _ = facts("ठीक है, fee ₹1,999 होगी।", ("release_fee", "info", 1999, "fee 1999 होगी"))
    assert found[0]["quote"] == "fee ₹1,999 होगी।"


def test_fee_said_with_a_yes_is_its_own_fact():
    found, _ = facts("Yes, but the fee is ₹1,999.", ("frees", "yes", 1999, "Yes, but the fee is ₹1,999."))
    assert [(f["topic"], f["answer"], f["amount"]) for f in found] == [("frees", "yes", None), ("release_fee", "info", 1999)]
    found, _ = facts("haan, charges 1500", ("joins", "yes", 1500, "haan, charges 1500"), question="joins")
    assert found[1]["topic"] == "join_fee"
    found, _ = facts("haan 499", ("frees", "yes", 499, "haan 499"), ("release_fee", "info", 499, "499"))
    assert len(found) == 2
    found, _ = facts("nahi, 20400 dekar close karo", ("frees", "no", 20400, "nahi, 20400 dekar close karo"))
    assert [f["topic"] for f in found] == ["frees"]  # a closing amount beside a no is not a release fee


@pytest.mark.parametrize("answers, kept", [
    (["info"], "unclear"), (["yes", "needs_approval"], "needs_approval"), (["yes", "yes_if"], "yes_if"),
    (["no", "yes"], "no"), (["unclear", "yes_if"], "unclear"), (["needs_approval", "unclear"], "needs_approval")])
def test_less_favourable_answer_counts(answers, kept):
    found, _ = facts("dekhte hain", *[("frees", a, -1, "dekhte hain") for a in answers])
    assert [f["answer"] for f in found] == [kept]


def test_number_topic_without_a_number_is_an_open_answer():
    found, _ = facts("around twenty one thousand", ("payoff", "info", -1, "around twenty one thousand"), question="payoff")
    assert (found[0]["answer"], found[0]["amount"]) == ("needs_approval", None)


def test_larger_of_two_fees_counts():
    found, _ = facts("fee 499, nahi 999, nahi 799", ("release_fee", "info", 499, "fee 499"),
                     ("release_fee", "info", 999, "999"), ("release_fee", "info", 799, "799"))
    assert [f["amount"] for f in found] == [999]


def test_number_that_105b_missed():
    said, yes = "Yes, but the fee is ₹1,999.", ("frees", "yes", -1, "Yes")
    found, _ = facts(said, yes, number=("release_fee", 0.95))
    assert found[1] == {"topic": "release_fee", "answer": "info", "amount": 1999, "quote": said}
    assert len(facts(said, yes, number=("release_fee", 0.5))[0]) == 1   # not sure enough
    assert len(facts(said, yes, number=("none", 0.95))[0]) == 1         # "twenty-two carat"
    found, _ = facts("payoff around 21000", ("payoff", "needs_approval", -1, "around 21000"), number=("payoff", 0.95))
    assert [(f["answer"], f["amount"]) for f in found] == [("needs_approval", None)]  # 105B heard "around"; that stands
    fake = Fake([("release_fee", "info", 1999, "fee is ₹1,999")])
    understand(fake, "frees", said)
    assert not fake.asked  # nothing missing and no yes to check


def test_yes_that_pushes_for_money_is_blocked():
    said = "Yes yes madam, no problem, first you transfer the money."
    assert facts(said, ("frees", "yes", -1, "Yes yes madam"), pushing=0.95)[1] is False
    assert facts(said, ("frees", "no", -1, "no problem"), pushing=0.95)[1] is True  # nothing to block


def test_yes_that_only_promises_an_answer_later_is_blocked():
    said = "First we must see the jewel, only then can we say."
    assert facts(said, ("frees", "yes_if", -1, said), later=(0.9, 0.9))[1] is False
    assert facts(said, ("frees", "yes_if", -1, said), later=(0.3, 0.8))[1] is False  # the two questions are averaged
    assert facts(said, ("frees", "yes_if", -1, said), later=(0.1, 0.8))[1] is True
    assert facts(said, ("frees", "needs_approval", -1, said), later=(0.9, 0.9))[1] is True  # nothing to block


def test_prism_can_only_block(caplog):
    said, yes, no = "ho sakta hai", ("frees", "yes", -1, "ho sakta hai"), ("frees", "no", -1, "ho sakta hai")
    assert facts(said, yes)[1] is True
    found, agreed = facts(said, yes, yes=0.3)
    assert agreed is False and found[0]["answer"] == "yes"
    found, agreed = facts(said, no, yes=1.0)
    assert agreed is True and found[0]["answer"] == "no"
    assert not caplog.records
    assert facts(said, yes, yes=TimeoutError())[1] is False  # nobody checked it, so a person must
    assert facts(said, no, yes=TimeoutError())[1] is True
    assert "not double-checked" in caplog.text and said not in caplog.text


def test_spoken_numbers_stay_out_of_the_log(caplog):
    facts("haan, 20400 aur 499", ("frees", "yes", -1, "haan"), yes=TimeoutError())
    assert "frees and 2 numbers not double-checked" in caplog.text
    assert "20400" not in caplog.text and "499" not in caplog.text


def test_many_numbers_cannot_flood_the_check():
    fake = Fake([("frees", "yes", -1, "haan")])
    understand(fake, "frees", "haan " + " ".join(str(n) for n in range(100, 400)))
    assert len([q for q in fake.asked[0][1] if q.isdigit()]) == 5


def test_models_see_only_the_question_and_the_words():
    fake = Fake([("frees", "yes", -1, "haan"), ("joins", "yes_if", -1, "haan"), ("release_fee", "info", 499, "haan")])
    understand(fake, "frees", "haan")
    assert fake.sent == [{"question": "frees", "transcript": "haan"}]
    (state, questions), = fake.asked
    assert state["answer"] == "haan" and "?" in state["question"] and set(questions) == {"frees", "joins", "money", "promise", "known"}


def test_quote_that_runs_on_keeps_the_lenders_words():
    said = "Haan, lekin fee nineteen ninety-nine hogi."
    runaway = "Haan, lekin fee nineteen ninety-clear agreement. It is still yes if they also say a fee or how many days it takes"
    found, _ = facts(said, ("frees", "yes", 1999, runaway))
    assert [(f["topic"], f["amount"]) for f in found] == [("frees", None), ("release_fee", 1999)]
    assert found[0]["quote"] == "Haan, lekin fee nineteen"
    assert facts("Haan, dekhte hain", ("frees", "yes", -1, "Haan, dekhte agreement. It is still yes if they"))[0] == []  # two words prove little


def test_words_no_fact_covers_are_read_once_more():
    said, first = "Nahi, na extra gold lete hain, na doosre loans.", ("takes", "no", -1, "Nahi, na extra gold lete hain")
    joins = ("joins", "no", -1, "na doosre loans")
    fake = Fake([first], more=[joins], no=0.9)
    found, agreed = understand(fake, "takes", said)
    assert [(f["topic"], f["answer"]) for f in found] == [("takes", "no"), ("joins", "no")] and agreed
    assert fake.sent[1] == {"question": "other", "transcript": "na doosre loans."}
    assert len(facts(said, first, more=[joins], no=0.3, question="takes")[0]) == 1  # Prism did not hear that refusal
    assert len(facts(said, first, more=[joins], yes=TimeoutError(), question="takes")[0]) == 1  # or could not be asked
    found, _ = facts(said, first, more=[("takes", "yes", -1, "na doosre loans")], question="takes")
    assert [f["answer"] for f in found] == ["no"]  # a topic already answered stays as it was
    found, _ = facts("Sure, we can. The charge is 750 rupees.", ("frees", "yes", -1, "Sure, we can."),
                     more=[("other", "info", 750, "The charge is 750 rupees.")], number=("release_fee", 0.95))
    assert [f["topic"] for f in found] == ["frees", "release_fee"]  # "other" must not use up the number
    fake = Fake([first], more=TimeoutError())
    assert len(understand(fake, "takes", said)[0]) == 1  # the first reading is enough to go on


def test_nothing_is_read_twice_without_need():
    for said, quote in (("Haan, ho jayega.", "ho jayega"), ("Haan ji sahi hai, le aaiye", "le aaiye"), ("Le aaiye", "Le aaiye")):
        fake = Fake([("takes", "yes", -1, quote)])
        understand(fake, "takes", said)
        assert len(fake.sent) == 1, said


@pytest.mark.parametrize("said, n", [
    ("Le sakte hain, testing mein teen din lagenge.", 3), ("ले लेंगे, जाँच में चार दिन लगेंगे", 4), ("ले लेंगे, पाँच दिन", 5),
    ("எடுத்துக்கலாம், மூணு நாள் ஆகும்", 3), ("எடுத்துக்கலாம், ரெண்டு நாள்ல சொல்றோம்", 2)])
def test_days_in_hindi_and_tamil_words(said, n):
    found, _ = facts(said, ("takes", "yes", -1, said), question="takes", number=("intake_days", 0.9))
    assert [(f["topic"], f["amount"]) for f in found] == [("takes", None), ("intake_days", n)]


def test_prism_sorts_open_answers_but_never_closes_them():
    said, unsure = "Pehle branch aaiye", ("frees", "needs_approval", -1, "Pehle branch aaiye")
    assert facts(said, unsure, kind="unclear")[0][0]["answer"] == "unclear"
    assert facts(said, unsure, kind="needs_approval")[0][0]["answer"] == "needs_approval"
    assert facts(said, unsure, yes=TimeoutError()) == ([dict(zip(("topic", "answer", "amount", "quote"), (*unsure[:2], None, said)))], True)
    fake = Fake([unsure], kind="unclear")
    understand(fake, "frees", said)
    assert set(fake.asked[0][1]["frees"]["criteria"]) == {"needs_approval", "unclear"}


def test_broken_reply_is_an_error_not_a_guess():
    with pytest.raises(ValueError):
        facts("haan", ("frees", "probably", -1, "haan"))


@pytest.mark.parametrize("answer, texts", [
    (True, ["haan", "Haan ji, sahi hai", "हाँ", "हां जी।", "ஆமா", "ஆமாம்", "சரி", "சரி, கேளுங்க", "yes", "Yes, that's right."]),
    (False, ["nahi", "नहीं", "இல்ல", "வேண்டாம்", "nahi, sahi nahi hai", "No.", "सही नहीं है", "haan nahi", "not now"]),
    (None, ["", "haan, lekin manager se poochna hoga", "Fee 499", "haan 499", "எனக்கு புரியல", "maybe", "hai"])])
def test_yes_or_no(answer, texts):
    for text in texts:
        assert yes_or_no(text) is answer, text


@pytest.mark.parametrize("answer, texts", [
    ("yes", ["sure", "Sure.", "Yes!", "haan ji", "हाँ जी", "ஆமா", "yes yes, sure"]),
    ("no", ["No.", "nahi ji", "नहीं", "இல்லை", "nope"]),
    # "go on", "I'm listening", "what?", "not now" and both at once are not an answer to rely on
    (None, ["", "ok", "ji", "theek hai", "சரி", "haan poochiye", "yes, go ahead", "haan?", "not now", "haan nahi", "yes 499",
            "haan, manager se poochna hoga", "maybe"])])
def test_only_a_plain_answer_from_a_lender_skips_sarvam(answer, texts):
    for text in texts:
        assert (plain_fact("joins", text) or {}).get("answer") == answer, text
        assert plain_fact("join_fee", text) is None, text


def test_only_a_bare_number_skips_sarvam():
    for text, n in {"499": 499, "₹1,999": 1_999, "Rs. 500": 500, "20400 rupees": 20_400, "0": 0}.items():
        assert plain_fact("join_fee", text) == {"topic": "join_fee", "answer": "info", "amount": n, "quote": text}
        assert plain_fact("joins", text) is None
    for text in ("around 500", "500 or 600", "499?", "2 lakh", "4.5", "-5", "10%", "3 days", ""):
        assert plain_fact("join_fee", text) is None, text


def lines(name):
    return json.loads(Path(f"data/{name}.json").read_text(encoding="utf-8"))


# The floors are the scores reached on 25 Dec. See docs/understanding.md
@pytest.mark.parametrize("name, need", [("lender_lines", 38), ("heard_lines", 13), ("fresh_lines", 14),
                                        ("blind_lines", 17), ("check_first_lines", 4)])
def test_real_answers(name, need, caplog):
    """Replays saved Sarvam answers. `-s` prints the misses."""
    client, wrong, false_yes, stopped, blocked, as_good = Sarvam(), [], [], [], [], 0
    for row in lines(name):
        found, agreed = understand(client, row["question"], row["say"])
        got = sorted([f["topic"], f["answer"], -1 if f["amount"] is None else f["amount"]] for f in found)
        stopped_push = row["id"] in PUSHY[name] and not agreed  # a yes that pushes for money is right only if it is stopped
        same = [[t, EFFECT.get(a, a), n] for t, a, n in got] == [[t, EFFECT.get(a, a), n] for t, a, n in sorted(row["facts"])]
        as_good += stopped_push or (agreed and same)
        truth = {t: a for t, a, _ in row["facts"]}
        lies = [f["topic"] for f in found if f["answer"].startswith("yes") and truth.get(f["topic"], "unclear") in OPEN | {"no"}]
        if not (stopped_push or (agreed and got == sorted(row["facts"]))):
            wrong.append(row["id"])
            print(f"\n{row['id']} {row['say']}\n  want {sorted(row['facts'])}\n  got  {got}  agreed={agreed}")
        if lies:
            (false_yes if agreed else stopped).append(row["id"])
        elif not agreed and row["id"] not in PUSHY[name]:
            blocked.append(row["id"])
    total = len(lines(name))
    print(f"\n{name}: {total - len(wrong)} of {total} right, {as_good} lead to the same plan. Wrong: {wrong} (prompt examples: {PROMPT_EXAMPLES & set(wrong) or 'none'})."
          f" Wrong yes let through: {false_yes}. Stopped by Prism: {stopped}. Real yes blocked: {blocked}")
    assert not false_yes
    assert total - len(wrong) >= need
    assert "not double-checked" not in caplog.text
