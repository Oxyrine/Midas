"""The plan explained: every sum on the page adds up, and "Why this plan?" is true. Made-up families only."""
import random

import pytest

from engine.planner import answered, demo, loan, plan, rank, simple_topup
from engine.trace import alternatives, compare, slowest, steps, tipping_fee, too_late
from tests.stress import family


def ready(**c):
    """The demo family once lender C has quoted its terms. Every yes is in."""
    h = demo()
    h["C"].update(payoff=20_400, release_days=2, release_fee=1_500, **c)
    return h


def total(rows):
    return sum(part["amount"] for part in rows["parts"])


def test_the_reviews_own_case_step_by_step():
    h = ready()
    p = plan(h, 25_000, free=True)
    rows = steps(h, p)
    assert p["cash"] == 10_500 == total(rows)
    assert rows["parts"] == [{"kind": "pay", "loan": "B", "amount": 9_000}, {"kind": "release_fee", "loan": "C", "amount": 1_500}]
    a = rows["loans"][0]
    assert (a["loan"], a["gold"], a["may_owe"], a["owed"], a["short"], a["pay"]) == ("A", 180_000, 153_000, 150_000, 0, 0)
    b = rows["loans"][1]
    assert (b["gold"], b["may_owe"], b["owed"], b["short"], b["pay"]) == (60_000, 51_000, 60_000, 9_000, 9_000)


def test_closing_a_loan_and_combining_loans_add_up():
    h = ready(frees=False)
    p = plan(h, 25_000, free=True)
    assert p["close"] == ("C",) and steps(h, p)["parts"] == [{"kind": "close", "loan": "C", "amount": 20_400}]
    h = demo()
    h["A"].update(joins=True, join_fee=1_500)
    p = plan(h, 25_000, free=True)
    rows = steps(h, p)
    assert p["join"]["takes"] == ("B", "C") and total(rows) == p["cash"] == 2_000
    assert [r["loan"] for r in rows["loans"]] == ["A"] and rows["loans"][0]["owed"] == 230_000  # the loans it took over are gone


@pytest.mark.parametrize("owed, short", [(51_000, 0), (51_001, 1), (50_999, 0)])
def test_the_limit_to_the_rupee(owed, short):
    h = {"A": loan(owed, {"chain": (60_000, False)})}
    assert steps(h, plan(h, 0))["loans"][0]["short"] == short


def test_why_this_plan_for_the_demo_family():
    h = ready()
    p = plan(h, 25_000, free=True)
    others = alternatives(h, 25_000, p)
    assert {key for key, _ in others} == {("A", "takes"), ("C", "frees")}
    assert [(key, other["cash"]) for key, other in others] == [(("C", "frees"), 20_400), (("A", "takes"), 24_000)]
    assert compare(p, others[0][1], h) == {"on": "cash", "this": 10_500, "other": 20_400, "more": 9_900}
    assert tipping_fee(h, 25_000, p, "C") == ("release_fee", 11_400)  # 9,000 + 11,400 is what closing the bangle loan takes
    h["B"]["refuses"] = "*"
    p = plan(h, 25_000, free=True)
    assert tipping_fee(h, 25_000, p, "C") == ("release_fee", 16_000)  # closing now leaves the chain loan short, so all the cash may go


def test_a_plan_that_rests_on_nobody_has_no_other():
    h = {"A": demo()["A"]}
    assert alternatives(h, 30_000, plan(h, 30_000, free=True)) == []


def families(n, seed):
    rng = random.Random(seed)
    for _ in range(n):
        h = family(rng)
        cash = round(simple_topup(h) * rng.uniform(0, 1.3))
        answers = {(i, q): rng.random() < 0.7 for i in h for q in ("joins", "takes", "frees")}
        yield answered(h, answers, True), cash


def test_what_must_hold_for_any_family():
    for h, cash in families(300, 11):
        p = plan(h, cash, free=True)
        rows = steps(h, p)
        assert total(rows) == p["cash"] <= cash                                   # never more than the family has
        jewels = [n for l in h.values() for n in l["items"]]
        held = [j["name"] for r in rows["loans"] for j in r["items"]]
        closed = {n for i in p["close"] for n in h[i]["items"]}
        assert len(held) == len(set(held)) and set(held) | closed == set(jewels)  # one jewel, one loan
        assert not any(h[src]["items"][n][1] for n, src, _ in p["moves"])         # must-keep gold never travels
        assert all(r["short"] <= r["pay"] or r["loan"] in p["unfixed"] for r in rows["loans"])
        for _, other in alternatives(h, cash, p):
            assert rank(other, h) >= rank(p, h)
            assert compare(p, other, h)["on"] in ("must_keep", "gold", "cash", "moves", None)


def test_the_tipping_fee_is_the_tipping_fee():
    checked = 0
    for h, cash in families(400, 5):
        p = plan(h, cash, free=True)
        for src in {s for _, s, _ in p["moves"]} | ({p["join"]["to"]} if p.get("join") else set()):
            if not (tip := tipping_fee(h, cash, p, src)):
                continue
            topic, most = tip
            under = plan({**h, src: dict(h[src], **{topic: most - 1})}, cash, free=True) if most else p
            over = plan({**h, src: dict(h[src], **{topic: most + 1})}, cash, free=True)
            assert rank(under, h)[:2] == rank(p, h)[:2] and uses(under, h, src, topic)
            assert not uses(over, h, src, topic) or rank(over, h)[:2] != rank(p, h)[:2]
            checked += 1
    assert checked > 50


def uses(p, h, i, topic):
    if topic == "join_fee":
        return bool(p.get("join")) and p["join"]["to"] == i
    return any(src == i for _, src, _ in p["moves"]) and i not in p["close"] and i not in (p.get("join") or {"takes": ()})["takes"]


def test_days_and_what_time_rules_out():
    h = ready()
    p = plan(h, 25_000, free=True)
    assert slowest(h, p) == {"loan": "A", "from": "C", "needed": 3, "left": 14}  # 2 days to get the bangle back, 1 to test it
    assert slowest(h, plan(without_moves(h), 40_000, free=True)) is None
    assert too_late(h, 25_000, p) is None
    h["A"]["deadline"] = 2
    p = plan(h, 25_000, free=True)
    assert p["moves"] == [("bangle2", "C", "B")] and p["pay"] == {"A": 22_500}  # still covered, for more cash
    assert too_late(h, 25_000, p) == {"loan": "A", "from": "C", "needed": 3, "left": 2}


def without_moves(h):
    return {i: dict(l, frees=False, refuses="*") for i, l in h.items()}
