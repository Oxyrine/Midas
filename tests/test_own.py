"""Somebody's own loans: Midas says what to ask, they ask, and they tell Midas what the lender said. Through the API, on saved answers."""
import json
import random

import pytest
from fastapi.testclient import TestClient
from test_api import MEENA_FORM, Page

from api import main, store
from api.call import Call
from api.models import Saved
from engine.planner import QUESTIONS, household
from sarvam.client import Sarvam

OWN = MEENA_FORM | {"own": True}


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    return TestClient(main.app, raise_server_exceptions=False)


def mine(http, **changes):
    page = Page(http)
    page.send("/household", "PUT", **OWN | changes)
    return page


def asked(page):
    return page.now["phase"], page.now["speaking_to"], page.now["asking"]


def ask_around(page, says):
    """Ask until there is nothing left to ask. says: what each lender answers. A lender with no line here does not know, or says no."""
    rung = []
    while page.now["phase"] != "done":
        if page.now["phase"] == "accept":
            page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
            continue
        _, loan, topic = asked(page)
        rung += [loan] if rung[-1:] != [loan] else []
        reply = says.get((loan, topic))
        if topic in ("joins", "takes", "frees"):
            page.send("/answer", answer=reply or "no")
        else:
            page.send("/answer", **({"amount": reply} if reply else {}))
    return rung


SAYS = {("A", "takes"): "yes", ("C", "frees"): "needs_approval", ("C", "payoff"): 20_400, ("C", "release_days"): 2}


def until_c_must_ask(http, says=SAYS):
    page = mine(http)
    page.send("/go")
    ask_around(page, says)
    return page


def test_each_lender_is_rung_once(http):
    """The planner's own order goes back and forth between lenders. A person would have to dial each time."""
    page = mine(http)
    page.send("/go")
    assert ask_around(page, SAYS) == ["A", "C", "B"]
    page = mine(http)
    page.send("/go")
    assert ask_around(page, SAYS | {("C", "frees"): "yes", ("C", "release_fee"): 499}) == ["A", "C"]
    assert page.now["plan"]["cash_now"] == 9_499


def test_no_pointless_question(http):
    """A person has to make every call, so a question whose answer can't matter is never asked."""
    page = mine(http)
    page.send("/go")
    while page.now["phase"] == "lender":
        _, loan, topic = asked(page)
        assert (loan, topic) != ("A", "frees")   # its necklace may never travel
        assert (loan, topic) != ("C", "takes")   # it has gold to spare
        assert not topic.endswith("_fee")        # nobody has said yes to anything, so there is no fee to ask about
        page.send("/answer", **({"answer": "no"} if topic in ("joins", "takes", "frees") else {}))
    assert page.now["phase"] == "done"


def test_the_first_question_is_ready_to_read_out(http):
    page = mine(http)
    assert page.now["own"] is True and page.now["simulated"] is False and page.now["opening"] == {"one_by_one": 31_500, "together": -500}
    page.send("/go")
    assert asked(page) == ("lender", "A", "joins")
    hello, question = page.now["say"]
    assert "AI assistant" in hello["text"] and "hamare teeno gold loans" in question["text"]
    assert "Meena" not in hello["text"] + hello["meaning"] + question["meaning"]
    assert question["meaning"] == "Can you combine all three of our gold loans into one?"


def test_it_can_ask_in_tamil(http):
    page = mine(http, ask_in="ta-IN")
    page.send("/go")
    assert all(line["language"] == "ta-IN" for line in page.now["say"])
    assert page.now["say"][1]["text"] == "எங்க மூணு நகைக் கடனையும் ஒரே கடனா மாத்த முடியுமா?"
    page.send("/answer", answer="no")
    assert page.now["say"][0]["text"] == "இந்தக் கடனுக்குக் கூடுதலா ஒரு வளையலை அடமானமா எடுத்துப்பீங்களா?"


def test_an_amount_needs_one_yes_from_the_family(http):
    """The family itself says the number, so there is no lender to read it back to: they check it on the page."""
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="no")
    page.send("/answer", answer="yes")
    page.send("/answer", answer="yes")
    assert asked(page) == ("lender", "C", "release_fee")
    page.send("/answer", amount=499)
    assert page.now["phase"] == "accept" and page.now["waiting"][0]["amount"] == 499 and page.now["plan"]["cash_now"] == 9_000
    page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
    assert page.now["plan"]["cash_now"] == 9_499
    page.send("/answer", amount=2)
    page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
    assert page.now["phase"] == "done" and page.now["plan"]["cash_now"] == 9_499
    assert page.now["next"]["action"] == "get_written" and [x["loan"] for x in page.now["letters"]] == ["A", "B", "C"]


def test_a_lender_who_must_ask_does_not_hold_up_the_rest(http):
    page = until_c_must_ask(http)
    assert page.now["phase"] == "done"
    assert {"loan": "C", "topic": "frees", "label": "needs_approval"} in page.now["answers"]
    assert "bangle lender has not answered yet" in page.now["say"][-1]["meaning"]
    page.send("/ask", loan="C", topic="frees")  # days later, the manager has answered
    assert asked(page) == ("lender", "C", "frees")
    ask_around(page, {("C", "frees"): "yes", ("C", "release_fee"): 499})
    assert page.now["plan"]["cash_now"] == 9_499


def test_only_an_open_answer_can_be_asked_for_again(http):
    page = until_c_must_ask(http)
    page.send("/ask", ok=409, loan="A", topic="joins")  # a clear no stands
    page.send("/ask", ok=422, loan="A", topic="made up")
    assert page.now["phase"] == "done"


def test_stopping_and_carrying_on(http):
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="no")
    page.send("/go", yes=False)
    assert page.now["phase"] == "done" and "so far is ₹9,000" in page.now["say"][0]["meaning"]  # the takes yes is still a hope
    page.send("/go")
    assert asked(page) == ("lender", "A", "takes")


def test_the_family_not_knowing_a_number_leaves_it_open(http):
    page = mine(http)
    page.send("/go")
    for reply in ("no", "yes", "yes"):
        page.send("/answer", answer=reply)
    page.send("/answer")  # "They don't know"
    assert asked(page) == ("lender", "C", "release_days")
    page.send("/answer")
    assert page.now["phase"] == "done" and {"loan": "C", "topic": "release_fee"} in page.now["plus"]
    page.send("/ask", loan="C", topic="release_fee")
    assert asked(page) == ("lender", "C", "release_fee")


def test_words_that_are_no_answer_open_the_buttons(http):
    page = mine(http)
    page.send("/go")
    page.send("/text", text="are you a robot")
    assert asked(page) == ("lender", "A", "joins") and page.now["fallback"] == "buttons" and not page.now["answers"]


def test_a_rough_amount_is_asked_for_again_not_skipped():
    """"Around 20000" is no answer Midas may use, but the family has an amount in hand, so it gets the box to type it in."""
    call = Call()
    call.household(household("random", random.Random(1)), 25_000, True)
    call.go()
    while call.topic in QUESTIONS:
        call.lender_says("no", [{"topic": call.topic, "answer": "no", "amount": None}], typed=True)
    here = call.loan, call.topic
    call.aside("dont_know", "around 20000", typed=True)
    assert (call.loan, call.topic) == here and call.fallback == "buttons" and not call.waiting
    call.aside("dont_know", "they don't know", typed=True)
    assert (call.loan, call.topic) != here or call.phase == "done"


def test_a_doubtful_number_stays_on_the_page(http):
    page = until_c_must_ask(http, {k: v for k, v in SAYS.items() if k[1] != "payoff"})
    page.send("/ask", loan="C", topic="payoff")
    assert asked(page) == ("lender", "C", "payoff")
    page.send("/answer", amount=2_400)
    card = page.now["waiting"][0]
    page.send(f"/facts/{card['id']}", accept=True)
    assert page.now["phase"] == "accept" and page.now["waiting"][0]["doubts"] == ["closing amount is lower than the debt"]
    page.send(f"/facts/{card['id']}", amount=20_400)
    assert page.now["loans"]["C"]["payoff"] == 20_400


def test_a_plan_comes_back_from_the_browser(http):
    """The server forgets after an hour. The browser keeps the plan, and hands it back."""
    page = until_c_must_ask(http)
    page.send("/ask", loan="C", topic="frees")
    ask_around(page, {("C", "frees"): "yes", ("C", "release_fee"): 499})
    page.send("/written", **paper(page))
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    same = ("own", "phase", "loans", "cash", "plan", "plus", "status", "next", "letters", "saved")
    assert {k: back[k] for k in same} == {k: page.now[k] for k in same}
    assert sorted(map(str, back["answers"])) == sorted(map(str, page.now["answers"])) and back["can_undo"] is False


def test_a_plan_nobody_has_asked_about_yet_comes_back_at_the_start(http):
    page = mine(http)
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["phase"] == "start" and back["own"] and back["opening"] == page.now["opening"]


@pytest.mark.parametrize("spoil", [
    lambda s: s["answers"].append({"loan": "D", "topic": "takes", "label": "yes"}),
    lambda s: s["answers"].append({"loan": "C", "topic": "payoff", "label": "yes"}),
    lambda s: s["numbers"].append({"loan": "C", "topic": "owed", "amount": 1}),
    lambda s: s["numbers"].append({"loan": "C", "topic": "payoff", "amount": -1}),
    lambda s: (s["loans"].pop(), s["answers"].append({"loan": "C", "topic": "takes", "label": "yes"})),
    lambda s: s.update(answers=s["answers"] * 60), lambda s: s.update(status="ready_to_start")])
def test_a_spoiled_plan_is_refused(http, spoil):
    saved = until_c_must_ask(http).now["saved"]
    spoil(saved)
    assert http.post("/api/sessions", json={"saved": saved}).status_code == 422


def test_a_forged_confirmation_counts_for_nothing(http):
    saved = until_c_must_ask(http).now["saved"]
    saved["written"].append({"loan": "C", "what": "everything is ready"})
    assert http.post("/api/sessions", json={"saved": saved}).json()["saved"]["written"] == []


def test_the_sample_family_is_never_saved(http):
    assert Page(http).now["saved"] is None and Page(http).now["own"] is False


def test_gold_by_weight(http):
    """People know the grams on the pawn ticket better than the rupees. 22 carat at ₹9,000: 12.5 g is ₹1,12,500."""
    loans = [{"owed": 90_000, "deadline": 14, "jewels": [{"name": "bangle", "grams": 12.5}, {"name": "ring", "grams": 0.33}]}]
    page = mine(http, loans=loans, rate=9_001)
    assert [j["value"] for j in page.now["loans"]["A"]["items"]] == [112_512, 2_970]  # never rounded up
    for bad in ({"rate": None}, {"rate": 0}, {"loans": [loans[0] | {"jewels": [{"name": "ring", "grams": 2, "value": 9}]}]},
                {"loans": [loans[0] | {"jewels": [{"name": "ring"}]}]}, {"loans": [loans[0] | {"jewels": [{"name": "ring", "grams": 0}]}]},
                {"loans": [loans[0] | {"jewels": [{"name": "ring", "grams": 1_001}]}]}):
        page.send("/household", "PUT", ok=422, **OWN | {"loans": loans, "rate": 9_001} | bad)


def test_any_family_reaches_an_end_and_comes_back():
    """Random loans and random replies. Every rescue ends, and what the browser keeps brings the same plan back."""
    rng = random.Random(7)
    for _ in range(60):
        call, turns = Call(), 0
        call.household(household(rng.choice(["random", "stretched"]), rng), rng.randrange(0, 60_000, 500), True, rng.choice(["hi-IN", "ta-IN"]))
        call.go()
        while call.phase != "done":
            turns += 1
            assert turns < 60
            if call.phase == "accept":
                call.decide(call.waiting[0]["id"], accept=True)
                if call.phase == "accept":  # the engine doubts it, so the family asks again and leaves it open
                    call.decide(call.waiting[0]["id"])
                    call.lender_says("", [], typed=True)
                continue
            assert call.phase == "lender" and call.say
            topic = call.topic
            answer = rng.choice(["yes", "yes_if", "needs_approval", "no", "unclear"]) if topic in QUESTIONS else "info"
            amount = None if topic in QUESTIONS else rng.choice([None, 0, 2, 499, call.rescue.loans[call.loan]["owed"]])
            call.lender_says("ok" if amount is not None or topic in QUESTIONS else "",
                             [{"topic": topic, "answer": answer, "amount": amount}], typed=True)
        kept = Saved(**json.loads(json.dumps(call.view()["saved"])))
        back = Call()
        back.restore(kept.for_engine(), kept.cash, kept.ask_in, [(x.loan, x.topic, x.label, x.condition) for x in kept.answers],
                     [(x.loan, x.topic, x.amount) for x in kept.numbers], [])
        assert back.view()["plan"] == call.view()["plan"] and back.view()["saved"] == call.view()["saved"]


def loans_of_two(http, cash=25_000):
    """Two loans over their limits and no gold to spare, so there is nothing to ask any lender."""
    return mine(http, cash=cash, loans=[
        {"owed": 150_000, "deadline": 14, "limit": None, "jewels": [{"name": "necklace", "value": 150_000}]},
        {"owed": 60_000, "deadline": 14, "limit": None, "jewels": [{"name": "chain", "value": 60_000}]}])


def firm(page):
    return {i: loan["firm"] for i, loan in page.now["loans"].items()}


def test_the_page_can_tell_a_hope_from_a_yes_and_a_yes_from_paper(http):
    page = mine(http)
    assert firm(page) == {"A": "hoped", "B": "hoped", "C": "hoped"}  # combined into one, and nobody has been asked yet
    page.send("/go")
    page.send("/answer", answer="no")
    page.send("/answer", answer="yes")
    assert firm(page)["A"] == "hoped"  # lender A will take a bangle, but lender C has not said it will let one go
    ask_around(page, SAYS | {("C", "frees"): "yes", ("C", "release_fee"): 499})
    assert firm(page) == {"A": "said", "B": "hoped", "C": None}  # B is covered by cash, and nobody has said how much is due
    confirm_until(page, None)
    assert firm(page) == {"A": "written", "B": "written", "C": None} and page.now["status"] == "ready_to_start"


def test_a_loan_that_stays_short_is_never_called_covered(http):
    page = loans_of_two(http)
    page.send("/go")
    assert firm(page) == {"A": "hoped", "B": None} and page.now["plan"]["unfixed"] == ["B"]


def test_the_amount_a_lender_wrote_down_is_checked_against_the_plan(http):
    page = loans_of_two(http)
    page.send("/go")
    letter = page.now["letters"][0]
    assert letter["next_topic"] == "exact amount due" and letter["quoted"] is None
    assert letter["asks"] == {"numbers": [{"field": "amount", "topic": "due", "needed": True}], "jewel": None, "condition": None, "refusable": False}
    due = {"loan": "A", "what": "exact amount due"}
    page.send("/written", ok=409, **due)  # a visitor's own plan is not settled by a click alone
    page.send("/written", amount=24_100, **due)
    letter = page.now["letters"][0]
    assert not letter["confirmed"] and letter["quoted"] == 24_100 and firm(page)["A"] == "hoped"
    page.send("/written", amount=22_500, **due)
    letter = page.now["letters"][0]
    assert letter["confirmed"] and letter["quoted"] is None and firm(page)["A"] == "written"
    page.send("/undo")
    assert not page.now["letters"][0]["confirmed"]


def paper(page, **other):
    """What a lender's paper says when it agrees with the plan on everything it is asked for."""
    loan, what = page.now["next"]["loan"], page.now["next"]["topic"]
    asks = next(x["asks"] for x in page.now["letters"] if x["loan"] == loan)
    known = {(x["loan"], x["topic"]): x["amount"] for x in page.now["saved"]["numbers"]} | {(loan, "due"): page.now["plan"]["pay"].get(loan)}
    says = {n["field"]: known[loan, n["topic"]] for n in asks["numbers"] if n["needed"]}
    return {"loan": loan, "what": what, "names_jewel": bool(asks["jewel"]), "condition_met": bool(asks["condition"])} | says | other


def confirm_until(page, what):
    """Mark papers as confirmed, each saying what the plan counts on, until this one is next. None: until none is left."""
    while page.now["next"]["action"] == "get_written" and page.now["next"]["topic"] != what:
        page.send("/written", **paper(page))


CLOSE_C = SAYS | {("C", "frees"): "no"}


def test_a_closing_amount_on_paper_changes_the_plan(http):
    page = until_c_must_ask(http, CLOSE_C)
    confirm_until(page, "payoff quote")
    assert page.now["plan"]["cash_now"] == 20_400
    page.send("/written", loan="C", what="payoff quote", amount=21_000)
    assert page.now["plan"]["cash_now"] == 21_000 and page.now["loans"]["C"]["payoff"] == 21_000
    assert {"loan": "C", "what": "payoff quote"} in page.now["saved"]["written"] and "₹21,000" in page.now["say"][0]["meaning"]


def test_a_closing_amount_below_the_debt_is_not_believed(http):
    page = until_c_must_ask(http, CLOSE_C)
    confirm_until(page, "payoff quote")
    page.send("/written", loan="C", what="payoff quote", amount=2_400)
    letter = next(x for x in page.now["letters"] if x["loan"] == "C")
    assert letter["quoted"] == 2_400 and not letter["confirmed"] and page.now["plan"]["cash_now"] == 20_400


def test_a_confirmed_amount_stops_counting_when_the_plan_wants_another(http):
    """The first lender wrote ₹5,500. The second one's paper then asks more to close, so the plan changes and the first amount no longer counts."""
    page = mine(http, loans=[
        {"owed": 150_000, "deadline": 14, "limit": None, "jewels": [{"name": "necklace", "value": 150_000}]},
        {"owed": 16_000, "deadline": 60, "limit": None, "jewels": [{"name": "bangle", "value": 20_000}]}])
    page.send("/go")
    ask_around(page, {("A", "takes"): "yes", ("B", "payoff"): 16_000, ("B", "release_days"): 2})
    assert page.now["plan"]["pay"] == {"A": 5_500} and page.now["plan"]["close"] == ["B"]
    confirm_until(page, "payoff quote")
    assert {"loan": "A", "what": "exact amount due"} in page.now["saved"]["written"]
    page.send("/written", loan="B", what="payoff quote", amount=19_000)
    assert page.now["plan"]["cash_now"] == 21_500 and page.now["next"]["action"] == "ask"  # combining the loans is worth a question now
    page.send("/go")
    page.send("/answer", answer="no")
    assert page.now["plan"]["pay"] == {"A": 22_500} and page.now["plan"]["close"] == []
    assert {"loan": "A", "what": "exact amount due"} not in page.now["saved"]["written"] and firm(page)["A"] == "hoped"


def test_a_plan_with_nothing_but_paper_comes_back_where_it_was(http):
    page = loans_of_two(http)
    page.send("/go")
    page.send("/written", loan="A", what="exact amount due", amount=22_500)
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["phase"] == "done" and back["loans"] == page.now["loans"] and back["letters"][0]["confirmed"] is True


def conditions(page):
    return [(c["loan"], c["topic"], c["text"], c["state"]) for c in page.now["conditions"]]


def with_a_condition(http, condition="they test the bangle first"):
    """Lender A takes a bangle, but only on a condition. Lender C lets one go."""
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="no")
    page.send("/answer", answer="yes_if", **({"condition": condition} if condition else {}))
    ask_around(page, SAYS | {("C", "frees"): "yes", ("C", "release_fee"): 1_500})
    return page


def test_a_yes_with_a_condition_is_not_a_plain_yes(http):
    page = with_a_condition(http)
    assert conditions(page) == [("A", "takes", "they test the bangle first", "pending")]
    assert page.now["conditions"][0]["jewels"] == ["bangle2"]  # what it holds up
    assert firm(page)["A"] == "condition" and page.now["plan"]["cash_now"] == 10_500
    assert page.now["say"][0]["meaning"] == "The sum so far is ₹10,500. The necklace lender still has to give one detail."
    assert any("they test the bangle first" in line["text"] for line in page.now["log"])
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["conditions"] == page.now["conditions"] and back["loans"] == page.now["loans"]


def test_a_condition_nobody_wrote_down_still_holds_the_plan_back(http):
    page = with_a_condition(http, None)
    assert conditions(page) == [("A", "takes", None, "unknown")] and firm(page)["A"] == "condition"


def test_a_condition_is_settled_by_a_plain_yes(http):
    page = with_a_condition(http)
    page.send("/ask", loan="A", topic="takes")
    assert asked(page) == ("lender", "A", "takes")
    page.send("/answer", answer="yes")
    assert page.now["phase"] == "done" and firm(page)["A"] == "said"
    assert conditions(page) == [("A", "takes", "they test the bangle first", "said")]  # met, they say, but not on paper
    assert "If the lenders confirm it in writing, " in page.now["say"][0]["meaning"]
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["conditions"] == page.now["conditions"]


def test_a_condition_is_settled_by_the_lenders_paper(http):
    page = with_a_condition(http)
    confirm_until(page, None)
    assert [c["state"] for c in page.now["conditions"]] == ["written"] and firm(page)["A"] == "written" and page.now["status"] == "ready_to_start"
    assert page.now["say"][0]["meaning"].endswith("0 in total is now enough.") and "If the" not in page.now["say"][0]["meaning"]  # every paper is in, so no "if"


def test_a_no_after_a_condition_ends_it(http):
    page = with_a_condition(http)
    page.send("/ask", loan="A", topic="takes")
    page.send("/answer", answer="no")
    assert conditions(page) == [("A", "takes", "they test the bangle first", "refused")]
    assert ["bangle2", "C", "A"] not in page.now["plan"]["moves"]
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["conditions"] == page.now["conditions"]


def test_a_condition_can_be_corrected(http):
    page = with_a_condition(http)
    page.send("/ask", loan="A", topic="takes")
    page.send("/answer", answer="yes_if", condition="the manager approves the valuation")
    assert conditions(page) == [("A", "takes", "the manager approves the valuation", "pending")]


def test_a_condition_outlives_a_lender_who_must_ask_again(http):
    page = with_a_condition(http)
    page.send("/ask", loan="A", topic="takes")
    page.send("/answer", answer="needs_approval")
    assert page.now["conditions"] == [] and ["bangle2", "C", "A"] not in page.now["plan"]["moves"]  # an open answer is no yes
    page.send("/go", yes=False)
    page.send("/ask", loan="A", topic="takes")
    page.send("/answer", answer="yes")
    assert conditions(page) == [("A", "takes", "they test the bangle first", "said")]


def test_the_condition_in_a_lenders_own_words_is_kept(http):
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="no")
    page.send("/text", text="Haan, checking ke baad le sakte hain.")
    assert conditions(page) == [("A", "takes", "checking ke baad le sakte hain.", "pending")]


def test_a_number_of_days_is_never_written_as_money(http):
    page = until_c_must_ask(http)
    said = [line["text"] for line in page.now["log"] if line["who"] == "C"]
    assert "2 days" in said and "₹2" not in said and "₹20,400" in said


def test_a_manager_elsewhere_does_not_cut_this_call_short(http):
    """Lender A must ask a manager. Lender C has just said yes, so its fee and days are asked in the same call."""
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="needs_approval")
    page.send("/answer", answer="yes")
    page.send("/answer", answer="yes")
    assert asked(page) == ("lender", "C", "release_fee")


def test_a_numbered_jewel_keeps_one_space_in_a_letter(http):
    page = mine(http, loans=[OWN["loans"][0], OWN["loans"][1], OWN["loans"][2] | {"jewels": [
        {"name": "Bangle", "value": 30_000}, {"name": "Bangle 2", "value": 30_000}]}])
    page.send("/go")
    ask_around(page, SAYS | {("C", "frees"): "yes", ("C", "release_fee"): 499})
    letter = http.post(f"/api/sessions/{page.now['id']}/letter", json={"loan": "A", "language": "ta-IN"}).json()
    assert "Bangle 2" in letter["english"] and "Bangle  2" not in letter["english"] + letter["translated"]


def letter_for(http, page, loan, language="ta-IN"):
    r = http.post(f"/api/sessions/{page.now['id']}/letter", json={"loan": loan, "language": language})
    assert r.status_code == 200, r.text
    return r.json()


APPROVAL = "Manager must approve the bangle valuation"


def test_a_letter_asks_whether_the_condition_has_been_met(http):
    """The reviewer's own case: the condition was on the page and nowhere in the letter."""
    page = with_a_condition(http, APPROVAL)
    letter = letter_for(http, page, "A")
    ask = (f"You told us that your yes depends on the condition “{APPROVAL}”. "
           "Please tell us in writing whether this condition has been met.")
    parts = letter["english"].split("\n\n")
    assert parts.index(ask) == next(i for i, x in enumerate(parts) if "bangle 2 as extra gold" in x) + 1
    assert f"“{APPROVAL}” என்ற நிபந்தனை" in letter["translated"]
    assert APPROVAL not in letter_for(http, page, "C")["english"]  # another lender's business


def test_a_condition_nobody_knows_is_asked_for_in_the_letter(http):
    letter = letter_for(http, with_a_condition(http, None), "A")
    assert "“[what the condition is]”" in letter["english"] and "“[what the condition is]”" in letter["translated"]


@pytest.mark.parametrize("missing", ["condition_met", "names_jewel"])
def test_a_transfer_is_not_confirmed_while_something_is_open(http, missing):
    page = with_a_condition(http, APPROVAL)
    confirm_until(page, "accept bangle2")
    asks = next(x["asks"] for x in page.now["letters"] if x["loan"] == "A")
    assert asks["condition"] == {"text": APPROVAL} and asks["jewel"] == "bangle2" and asks["refusable"] is True
    page.send("/written", ok=409, **paper(page) | {missing: False})
    assert firm(page)["A"] == "condition"
    page.send("/written", **paper(page))
    assert conditions(page)[0][3] == "written"


def test_a_refusal_in_writing_redoes_the_plan(http):
    page = with_a_condition(http, APPROVAL)
    confirm_until(page, "accept bangle2")
    page.send("/written", loan="A", what="accept bangle2", refused=True)
    assert conditions(page) == [("A", "takes", APPROVAL, "refused")]
    assert ["bangle2", "C", "A"] not in page.now["plan"]["moves"] and page.now["phase"] == "done"
    page.send("/undo")
    assert conditions(page)[0][3] == "pending"


def test_other_terms_on_paper_change_the_plan(http):
    page = with_a_condition(http, APPROVAL)
    confirm_until(page, "part-release terms")
    page.send("/written", ok=409, loan="C", what="part-release terms", amount=1_500)  # and the days?
    page.send("/written", **paper(page, amount=2_000, days=3))
    assert page.now["plan"]["cash_now"] == 11_000 and "₹11,000" in page.now["say"][0]["meaning"]
    assert {"loan": "C", "what": "part-release terms"} in page.now["saved"]["written"]
    assert {"loan": "C", "topic": "release_days", "amount": 3} in page.now["saved"]["numbers"]


def test_a_return_date_past_the_deadline_undoes_the_transfer(http):
    """Lender C now needs 20 working days, and loan A has 14."""
    page = with_a_condition(http, APPROVAL)
    confirm_until(page, "part-release terms")
    page.send("/written", **paper(page, days=20))
    assert "bangle2" not in [name for name, *_ in page.now["plan"]["moves"]]
    assert {"loan": "C", "what": "part-release terms"} not in page.now["saved"]["written"]


def test_a_lower_value_on_paper_changes_the_plan(http):
    """The plan counted ₹30,000 for the bangle. At ₹20,000, loan A needs cash as well."""
    page = with_a_condition(http, APPROVAL)
    confirm_until(page, "accept bangle2")
    before = page.now["plan"]["cash_now"]
    page.send("/written", **paper(page, value=20_000))
    assert next(j["value"] for j in page.now["loans"]["C"]["items"] if j["name"] == "bangle2") == 20_000
    assert page.now["plan"]["cash_now"] != before
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["plan"] == page.now["plan"] and back["letters"] == page.now["letters"]


def test_more_time_in_writing_moves_the_deadline_and_keeps_every_answer(http):
    page = until_c_must_ask(http)
    assert page.now["plan"]["unfixed"] == ["B"]
    late = next(x for x in page.now["letters"] if x["kind"] == "more_time")
    assert late["next_topic"] == "more time" and [n["field"] for n in late["asks"]["numbers"]] == ["days"]
    answers = page.now["answers"]
    page.send("/written", ok=409, loan="B", what="more time")
    page.send("/written", ok=409, loan="A", what="more time", days=30)  # nobody asked that lender for more time
    page.send("/written", loan="B", what="more time", days=30)
    assert page.now["loans"]["B"]["deadline"] == 30 and page.now["answers"] == answers
    assert next(x for x in page.now["letters"] if x["kind"] == "more_time")["confirmed"] is True
    back = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert back["letters"] == page.now["letters"] and back["loans"] == page.now["loans"]


def explained(page):
    return {row["title"]: row["text"] for row in page.now["explain"]}


THIRDS = [{k: v for k, v in x.items() if k not in ("deadline", "limit")} | {"deadline": None} for x in MEENA_FORM["loans"]]


def test_the_page_can_tell_what_midas_assumed_from_what_the_visitor_typed(http):
    """An empty box used to be sent as 14 days and an 85% limit, and nobody could tell afterwards."""
    page = mine(http, loans=THIRDS)
    page.send("/go")
    ask_around(page, {("A", "takes"): "yes", ("C", "frees"): "yes", ("C", "release_fee"): 1_500})
    assumed = {(x["loan"], x["topic"]): x["value"] for x in page.now["trace"]["assumed"]}
    assert assumed == {(i, "limit"): 85 for i in "ABC"} | {(i, "deadline"): 14 for i in "ABC"} | {("C", "release_days"): 7, ("A", "intake_days"): 1}
    assert [x["deadline"] for x in page.now["saved"]["loans"]] == [None] * 3 == [x["limit"] for x in page.now["saved"]["loans"]]
    again = http.post("/api/sessions", json={"saved": page.now["saved"]}).json()
    assert again["trace"] == page.now["trace"] and again["saved"] == page.now["saved"]
    typed = mine(http, loans=[x | {"limit": 85, "deadline": 14} for x in THIRDS])
    assert not {x["topic"] for x in typed.now["trace"]["assumed"]} & {"limit", "deadline"}


def test_every_part_of_the_cash_is_shown_and_an_unknown_fee_says_so(http):
    page = mine(http)
    page.send("/go")
    ask_around(page, {("A", "takes"): "yes", ("C", "frees"): "yes", ("C", "release_days"): 2})
    parts = page.now["trace"]["parts"]
    assert sum(x["amount"] for x in parts) == page.now["plan"]["cash_now"] == 9_000
    assert [(x["kind"], x["loan"], x["known"]) for x in parts] == [("pay", "B", True), ("release_fee", "C", False)]


def test_why_this_plan(http):
    page = with_a_condition(http, "Manager must approve the bangle valuation")
    says = explained(page)
    assert list(says) == ["Why this one", "Next best", "What could change it", "Check first"]
    assert "covers all three loans" in says["Why this one"] and "₹31,500" in says["Why this one"]
    assert says["Next best"] == ("Closing the bangle loan so that its gold can move. Then you would need ₹20,000. That is ₹9,500 more. "
                                 "That counts on a yes from the chain lender, which nobody has asked for yet.")
    assert "the bangle lender's fee" in says["What could change it"] and "The necklace lender must value the bangle" in says["What could change it"]
    assert says["Check first"].startswith("The necklace lender")


def test_the_next_best_plan_says_when_it_covers_less(http):
    """The sample family, after the last lender said yes for a fee: the chain lender takes no gold, so without that yes its loan stays short."""
    page = Page(http, "judge")
    page.send("/text", text=main.LINES["demo"][4]["say"])
    while page.now["phase"] != "done":
        page.send("/text", text="Haan") if page.now["phase"] == "readback" else page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
    assert page.now["plan"]["cash_now"] == 9_499
    assert explained(page)["Next best"] == ("Closing the bangle loan so that its gold can move. Then the family would need ₹20,400 and "
                                            "the chain loan would stay short by ₹9,000. That covers fewer loans.")


def test_a_plan_that_covers_less_says_so(http):
    page = mine(http, cash=5_000)
    page.send("/go")
    ask_around(page, {})
    assert "₹5,000 does not cover every loan" in explained(page)["Why this one"] and page.now["plan"]["unfixed"]


def test_a_value_the_lender_wrote_is_marked_as_the_lenders(http):
    page = with_a_condition(http)
    confirm_until(page, "accept bangle2")
    page.send("/written", loan="A", what="accept bangle2", value=29_000, names_jewel=True, condition_met=True)
    jewel = next(j for row in page.now["trace"]["loans"] for j in row["items"] if j["name"] == "bangle2")
    assert jewel["value"] == 29_000 and jewel["from"] == "lender"
    assert http.post("/api/sessions", json={"saved": page.now["saved"]}).json()["trace"] == page.now["trace"]


def edit(page, change=None, **family):
    """Open "My loans", change something, save. The form sends back what the server last gave it."""
    saved = json.loads(json.dumps({k: page.now["saved"][k] for k in ("cash", "ask_in", "loans")}))
    if change:
        change(saved["loans"])
    page.send("/household", "PUT", **saved | family | {"own": True})


def everything(page):
    return page.now["answers"], page.now["saved"]["numbers"], page.now["saved"]["written"], conditions(page)


def test_changing_only_the_cash_keeps_every_answer(http):
    page = with_a_condition(http, "Manager must approve")
    before = everything(page)
    edit(page, cash=40_000)
    assert page.now["cash"] == 40_000 and page.now["phase"] == "done" and everything(page) == before and page.now["again"] == []


def test_a_limit_or_a_deadline_learned_later_keeps_every_answer(http):
    page = with_a_condition(http)
    before = everything(page)
    edit(page, lambda loans: loans[0].update(limit=80, deadline=9))
    assert everything(page)[0] == before[0] and page.now["loans"]["A"]["limit"] == 80 and page.now["again"] == []


def test_a_changed_loan_is_asked_about_again_and_the_page_says_which(http):
    page = with_a_condition(http)
    edit(page, lambda loans: loans[2].update(owed=25_000))  # the bangle loan
    kept = {(a["loan"], a["topic"]) for a in page.now["answers"]}
    assert ("A", "takes") in kept and not any(loan == "C" for loan, _ in kept)
    assert ("A", "joins") not in kept  # it was asked to take over the old debt
    again = {(x["loan"], x["topic"]) for x in page.now["again"]}
    assert {("A", "joins"), ("C", "frees"), ("C", "release_fee")} <= again and ("A", "takes") not in again
    assert not any(x["loan"] == "C" for x in page.now["saved"]["numbers"])


def test_changed_gold_undoes_the_yes_to_take_it(http):
    page = with_a_condition(http)
    edit(page, lambda loans: loans[2]["jewels"][1].update(value=20_000))
    assert ("A", "takes") not in {(a["loan"], a["topic"]) for a in page.now["answers"]} and page.now["conditions"] == []


def test_taking_a_loan_out_moves_the_answers_with_their_lenders(http):
    """Without the first loan, the bangle lender is the second one."""
    page = with_a_condition(http)
    edit(page, lambda loans: loans.pop(0))
    assert {"loan": "B", "topic": "frees", "label": "yes"} in page.now["answers"]
    assert {"loan": "B", "topic": "release_fee", "amount": 1_500} in page.now["saved"]["numbers"]


def test_a_paper_about_another_amount_does_not_survive_a_change_of_cash(http):
    page = loans_of_two(http)
    page.send("/go")
    page.send("/written", loan="A", what="exact amount due", amount=22_500)
    assert firm(page)["A"] == "written"
    edit(page, lambda loans: loans[0].update(limit=80))  # now 30,000 is due, not 22,500
    assert page.now["plan"]["pay"] != {"A": 22_500} and {"loan": "A", "what": "exact amount due"} not in page.now["saved"]["written"]


def test_the_page_says_what_midas_understood(http):
    page = mine(http)
    page.send("/go")
    page.send("/answer", answer="no")
    assert page.now["heard"] is None  # a button needs no explaining
    page.send("/text", text="Haan, checking ke baad le sakte hain.")
    heard = page.now["heard"]
    assert heard["typed"] is True and heard["understood"] == [{"topic": "takes", "label": "yes_if", "amount": None}]
