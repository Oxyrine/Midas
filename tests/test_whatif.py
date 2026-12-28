""" "What changes if they say no?": the preview is true, it changes nothing, and a cheaper plan that covers less never looks better."""
import copy
import random

import test_own
from test_own import ask_around, mine, with_a_condition

from api.call import Call
from engine.planner import QUESTIONS, household

http = test_own.http


def what_if(http, page, loan, topic, ok=200):
    r = http.post(page.url + "/what-if", json={"loan": loan, "topic": topic})
    assert r.status_code == ok, r.text
    return r.json()


def test_the_reviews_own_case(http):
    page = with_a_condition(http, "Manager must approve the bangle valuation")
    before = http.get(page.url).json()
    assert [(x["loan"], x["topic"]) for x in before["yeses"]] == [("A", "takes"), ("C", "frees")]
    seen = what_if(http, page, "A", "takes")
    assert seen["before"] | {"days": None} == {"covered": 3, "of": 3, "cash": 10_500, "moves": [["bangle2", "C", "A"]], "close": [], "days": None}
    assert seen["after"]["cash"] == 22_500 and seen["after"]["covered"] == 3
    assert seen["verdict"][0] == "You would need ₹12,000 more."
    assert seen["verdict"][1:3] == ["The chain loan would be combined into the bangle loan.", "The bangle would stay where it is."]
    assert seen["verdict"][-1] == "That counts on a yes from the bangle lender, which nobody has asked for yet."
    assert seen["next"] == "Ask the bangle lender: will it combine the loans?"
    assert http.get(page.url).json() == before  # nothing moved, not even the step


def test_cheaper_because_it_covers_less_is_said_first(http):
    """The sample family, once the bangle lender has let one go. The chain lender takes no gold, so without that yes there is ₹11,400 more to find."""
    page = mine(http, cash=15_000)
    page.send("/go")
    ask_around(page, {("A", "takes"): "yes", ("C", "frees"): "yes", ("C", "release_fee"): 1_500, ("C", "payoff"): 20_400})
    page.send("/ask", loan="B", topic="takes", ok=409)
    seen = what_if(http, page, "A", "takes")
    assert seen["after"]["cash"] < seen["before"]["cash"] == 10_500 and seen["after"]["covered"] == 2
    assert seen["verdict"][0].startswith("It looks cheaper only because the necklace loan is no longer covered. Covering all three loans would take ₹")
    assert seen["verdict"][1] == "The necklace loan would be short by ₹22,500."


def test_only_an_answer_the_plan_counts_on(http):
    page = with_a_condition(http)
    what_if(http, page, "B", "joins", ok=409)
    assert http.post(page.url + "/what-if", json={"loan": "Z", "topic": "takes"}).status_code == 422
    other = mine(http)
    what_if(http, other, "A", "takes", ok=409)  # still asking


def settled(rng):
    """A made-up family of somebody's own, once every lender has answered something."""
    call = Call()
    loans = household(rng.choice(["random", "stretched"]), rng)
    for l in loans.values():
        l["deadline"] = rng.choice([3, 8, 14, 30])
    call.household(loans, rng.randrange(0, 60_000, 500), True)
    if call.phase == "start":
        call.go()
    while call.phase != "done":
        if call.phase == "accept":
            item = call.waiting[0]
            call.decide(item["id"], **({"amount": 0} if item["doubts"] else {"accept": True}))  # a fee above all it could save
        elif call.topic in QUESTIONS:
            say = rng.choice(["yes", "yes", "yes_if", "no", "needs_approval"])
            call.lender_says("x", [{"topic": call.topic, "answer": say, "amount": None}], True)
        else:
            n = {"payoff": call.rescue.loans[call.loan]["owed"] + 300, "release_fee": 500, "join_fee": 900}.get(call.topic, rng.randint(1, 9))
            call.lender_says("x", [{"topic": call.topic, "answer": "info", "amount": n}], True)
    return call


KINDS = {"hope": "counts on a yes from", "cheaper": "It looks cheaper only because", "short": "short by", "time": "There is no time", "more": " more.", "gold": "would move", "stays": "would stay where",
         "closed": "would be closed"}  # "Nothing changes" is only a safety net: the plan rests on every yes listed


def test_the_preview_is_what_happens_when_they_do_say_no():
    rng, seen, n = random.Random(8), set(), 0
    for _ in range(250):
        call = settled(rng)
        for x in call.unsettled():
            key, before = (x["loan"], x["topic"]), copy.deepcopy(call.view())
            told = call.what_if(*key)
            assert call.view() == before
            seen |= {kind for kind, words in KINDS.items() if words in " ".join(told["verdict"])}
            if told["after"]["covered"] < told["before"]["covered"] and told["after"]["cash"] < told["before"]["cash"]:
                assert told["verdict"][0].startswith(KINDS["cheaper"])
            if not x["said"]:
                continue  # nobody has been asked, so there is nothing to take back
            call.ask(*key)
            call.lender_says("no", [{"topic": key[1], "answer": "no", "amount": None}], True)
            p = call.rescue.best_plan()
            assert (p["cash"], [list(m) for m in p["moves"]], len(call.rescue.loans) - len(p["unfixed"])) == (
                told["after"]["cash"], told["after"]["moves"], told["after"]["covered"])
            call.undo()
            call.undo()
            n += 1
    assert n > 100 and seen == set(KINDS), (n, set(KINDS) - seen)
