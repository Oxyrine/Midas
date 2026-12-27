"""Midas reference planner, tests and synthetic simulation.

Standard library only. Run: uv run python -m engine.planner
All households are invented. Percentages describe these generators, not real borrowers.
Money is whole rupees; limits are integer percent, so no float is used in a threshold check.
"""
from itertools import combinations, product
import random


def loan(owed, items, limit=85, deadline=14, release_fee=0, payoff=None,
         release_days=7, frees=True, refuses=(), joins=False, join_fee=0,
         intake_days=1):
    """items: name -> (value_inr, must_keep). deadline: working days from today.

    release_fee: charged once if any jewel leaves this loan while it stays open.
    payoff: the lender's written closing quote; defaults to the amount owed.
    release_days: working days before a jewel from this loan is back in hand.
    frees: False once this lender refuses part-release.
    refuses: jewel names this lender will not accept as an extra, or "*" for every jewel.
    joins: True if this lender would refinance the family's other loans into this one.
    join_fee: what it charges for doing that.
    intake_days: working days this lender needs to test a jewel and finish the papers.
    """
    return {"owed": owed, "items": items, "limit": limit, "deadline": deadline,
            "release_fee": release_fee, "payoff": owed if payoff is None else payoff,
            "release_days": release_days, "frees": frees, "refuses": refuses,
            "joins": joins, "join_fee": join_fee, "intake_days": intake_days}


def gold_value(grams, rate):
    """What gold is worth by weight, in whole rupees. Rounded down: a lender will not round up."""
    return int(grams * rate)


def band(total):
    """RBI limit for personal gold loans, picked from the borrower's total."""
    return 85 if total <= 250_000 else 80 if total <= 500_000 else 75


def gap(owed, value, limit, drop=0):
    """Cash needed to bring a loan within its limit, rounded up to a rupee."""
    left = owed * 10_000 - limit * value * (100 - drop)
    return max(0, -(-left // 10_000))


def simple_topup(loans, drop=0):
    return sum(gap(l["owed"], sum(v for v, _ in l["items"].values()), l["limit"], drop)
               for l in loans.values())


def rank(p, loans):
    """Lower is better: must-keep at risk, gold on unfixed loans, cash, jewels that travel."""
    left = [j for i in p["unfixed"] for j in loans[i]["items"].values()]
    return (sum(m for _, m in left), sum(v for v, _ in left), p["cash"], len(p["moves"]))


def plan(loans, cash, close=True, free=False, drop=0):
    """Best plan over every action, including one lender combining several loans.

    Combining: the receiving lender pays off the loans it takes over, holds all their gold,
    and must end inside its limit. A must-keep jewel never travels, so a loan holding one
    cannot be taken over. Only a lender with joins=True is considered.
    """
    names = [n for l in loans.values() for n in l["items"]]
    if len(names) != len(set(names)):
        raise ValueError("two jewels share a name; session.unique_names() renames them")
    best = split_plan(loans, cash, close, free, drop)
    for to, host in loans.items():
        others = [i for i in loans if i != to and not any(m for _, m in loans[i]["items"].values())
                  and loans[i]["release_days"] + host["intake_days"] <= host["deadline"]]
        for r in range(1, len(others) + 1 if host["joins"] else 1):
            for taken in combinations(others, r):
                owed = host["owed"] + sum(loans[i]["payoff"] for i in taken)
                items = dict(host["items"])
                for i in taken:
                    items.update(loans[i]["items"])
                merged = {i: l for i, l in loans.items() if i not in taken}
                merged[to] = dict(host, owed=owed, items=items, frees=False,
                                  limit=min(host["limit"], band(owed)))
                p = split_plan(merged, cash - host["join_fee"], close, free, drop, whole=to)
                if p is None:
                    continue
                p["cash"] += host["join_fee"]
                p["moves"] = [(n, i, to) for i in taken for n in loans[i]["items"]] + p["moves"]
                p["join"] = {"to": to, "takes": taken, "fee": host["join_fee"], "new_loan": owed}
                if best is None or rank(p, loans) < rank(best, loans):
                    best = p
    return best


def split_plan(loans, cash, close=True, free=False, drop=0, whole=None):
    """Best plan without combining. Ranked as in rank(). `whole` must be fixed, not closed.

    free=True lets a jewel leave an open loan (lender must agree). The source loan
    may be paid down in the same step. Lender replies live on each loan.
    """
    ids = list(loans)
    breached = {i for i in ids if gap(loans[i]["owed"], sum(v for v, _ in loans[i]["items"].values()),
                                      loans[i]["limit"], drop)}
    best = None
    for r in range(len(ids) + 1 if close else 1):
        for shut in combinations(ids, r):
            if whole in shut:
                continue
            open_ = [i for i in ids if i not in shut]
            jewels, choices = [], []
            for i in ids:
                for name, (value, must) in loans[i]["items"].items():
                    targets = [t for t in open_ if t != i and t in breached
                               and loans[t]["deadline"] >= loans[i]["release_days"] + loans[t]["intake_days"]
                               and "*" not in loans[t]["refuses"]
                               and name not in loans[t]["refuses"]]
                    if i in shut:
                        opts = [None] + ([] if must else targets)
                    else:
                        opts = [i] + (targets if free and loans[i]["frees"] and not must else [])
                    jewels.append((i, name, value, must))
                    choices.append(opts)
            for where in product(*choices):
                held = dict.fromkeys(open_, 0)
                moves = []
                for (src, name, value, _), to in zip(jewels, where):
                    if to is not None:
                        held[to] += value
                        if to != src:
                            moves.append((name, src, to))
                if any(held[i] == 0 for i in open_):
                    continue
                need = {i: gap(loans[i]["owed"], held[i], loans[i]["limit"], drop) for i in open_}
                sources = {src for _, src, _ in moves if src in open_}
                may_leave = [i for i in open_ if need[i] and i not in sources and i != whole]
                base = (sum(loans[i]["payoff"] for i in shut)
                        + sum(loans[i]["release_fee"] for i in sources))
                for k in range(len(may_leave) + 1):
                    for left in combinations(may_leave, k):
                        spend = base + sum(c for i, c in need.items() if i not in left)
                        if spend > cash:
                            continue
                        risk = sum(m for i in left for _, m in loans[i]["items"].values())
                        gold = sum(v for i in left for v, _ in loans[i]["items"].values())
                        key = (risk, gold, spend, len(moves))
                        if best is None or key < best[0]:
                            best = (key, {"cash": spend, "close": shut, "moves": moves,
                                          "pay": {i: c for i, c in need.items() if c and i not in left},
                                          "unfixed": left})
    return best and best[1]


def demo(deadline=14):
    return {"A": loan(150_000, {"necklace": (150_000, True)}, deadline=deadline),
            "B": loan(60_000, {"chain": (60_000, False)}, deadline=deadline),
            "C": loan(20_000, {"bangle1": (30_000, False), "bangle2": (30_000, False)}, deadline=60)}


def needs(p, loans):
    """Every lender yes a plan depends on. A plan is ready only when all are confirmed."""
    asks = {("payoff quote", i) for i in p["close"]} | {("exact amount due", i) for i in p["pay"]}
    joined = p.get("join")
    if joined:
        asks |= {("written refinance offer", joined["to"])} | {("payoff quote", i) for i in joined["takes"]}
    for name, src, to in p["moves"]:
        if joined and to == joined["to"] and src in joined["takes"]:
            continue
        asks.add(("accept " + name, to))
        asks.add(("release date" if src in p["close"] else "part-release terms", src))
    return asks


QUESTIONS = {"joins": "Will you combine her other loans into yours?",
             "takes": "Will you accept an extra jewel?",
             "frees": "Will you free a jewel while the loan stays open?"}


def answered(loans, answers, guess):
    """Loans as they would look if every unanswered question got the answer `guess`."""
    out = {}
    for i, l in loans.items():
        say = {q: answers.get((i, q), guess) for q in QUESTIONS}
        out[i] = dict(l, joins=say["joins"], frees=say["frees"], refuses=l["refuses"] if say["takes"] else "*")
    return out


def next_question(loans, cash, answers):
    """Pick the question whose "no" would hurt the best hoped-for plan the most.

    Returns (question or None, hoped-for plan, [(question, plan if the answer is no), ...]).
    Stops when the plan stays equally good even if every open answer turns out to be no.
    """
    hope = answered(loans, answers, True)
    best = plan(hope, cash, free=True)
    if rank(best, loans) == rank(plan(answered(loans, answers, False), cash, free=True), loans):
        return None, best, []
    table = []
    for i in loans:
        for q in QUESTIONS:
            if (i, q) not in answers:
                no = plan(answered(loans, {**answers, (i, q): False}, True), cash, free=True)
                table.append(((i, q), no))
    table.sort(key=lambda row: rank(row[1], loans), reverse=True)  # worst "no" first
    return table[0][0], best, table


def ask_all(loans, cash, truth):
    """Run the picker against a set of true answers. Returns the settled plan and questions asked."""
    answers, asked = {}, []
    while True:
        q, best, _ = next_question(loans, cash, answers)
        if q is None:
            return best, asked
        answers[q] = truth[q]
        asked.append(q)


def certainty(p, loans, confirmed):
    if p["unfixed"]:
        return "partly_fixed"
    return "lender_confirmed" if needs(p, loans) <= confirmed else "estimate"


def story():
    """The demo: the plan changes as made-up lenders reply. Cash is 25,000."""
    h, out = demo(), []

    def step(label, free=False):
        p = plan(h, 25_000, free=free)
        out.append((label, p))
        return p

    assert simple_topup(h) == 31_500
    assert step("first idea")["cash"] == 20_000
    h["C"].update(payoff=20_400, release_days=2)
    p = step("C quotes 20,400 and 2 working days")
    assert p["cash"] == 20_400 and not p["unfixed"]
    h["B"]["refuses"] = "*"
    full = plan(h, 10**9)
    assert full["cash"] == 29_400  # over budget, so the full plan is dropped
    p = step("B refuses extra jewels")
    assert p["unfixed"] == ("B",) and p["cash"] <= 25_000
    h["C"]["release_fee"] = 499
    p = step("C confirms part-release for 499", free=True)
    assert p["cash"] == 9_499 and not p["unfixed"]
    assert certainty(p, h, set()) == "estimate"
    assert certainty(p, h, needs(p, h)) == "lender_confirmed"
    assert certainty(p, h, needs(p, h) - {next(iter(needs(p, h)))}) == "estimate"
    out.append(("still to confirm", sorted(needs(p, h))))
    return out


def tests():
    assert simple_topup(demo()) == 31_500
    assert simple_topup(demo(), 5) == 40_425
    assert plan(demo(), 25_000)["cash"] == 20_000
    assert plan(demo(), 25_000, drop=5)["cash"] == 24_650
    assert plan(demo(), 25_000, free=True)["cash"] == 9_000
    assert plan(demo(), 25_000, free=True, drop=5)["cash"] == 16_200
    late = plan(demo(3), 25_000)
    assert late["pay"] == {"A": 22_500} and late["unfixed"] == ("B",)
    poor = plan(demo(), 10_000)
    assert poor["pay"] == {"B": 9_000} and poor["unfixed"] == ("A",)
    one = {"A": demo()["A"]}
    assert plan(one, 30_000, free=True)["cash"] == 22_500
    fine = {"A": loan(100_000, {"n": (150_000, True)})}
    assert plan(fine, 0)["cash"] == 0
    assert gap(145_600, 150_000, 85) == 18_100
    paid = {"A": demo()["A"], "D": loan(40_000, {"d1": (30_000, False), "d2": (40_000, False)})}
    assert simple_topup(paid) == 22_500 and plan(paid, 30_000, free=True)["cash"] == 6_000
    fee = demo()
    fee["C"]["release_fee"] = 499
    assert plan(fee, 25_000, free=True)["cash"] == 9_499
    fee["C"]["release_fee"] = 12_000  # a high fee makes closing C cheaper again
    assert plan(fee, 25_000, free=True)["cash"] == 20_000
    refused = demo()
    refused["C"]["frees"] = False
    assert plan(refused, 25_000, free=True)["cash"] == 20_000
    story()
    both = demo()
    both["A"]["joins"] = True
    p = plan(both, 25_000, free=True)
    assert p["cash"] == 500 and p["join"]["to"] == "A" and p["join"]["takes"] == ("B", "C")
    assert ("written refinance offer", "A") in needs(p, both)
    both["A"]["join_fee"] = 1_500
    assert plan(both, 25_000, free=True)["cash"] == 2_000
    only_c = demo()
    only_c["C"]["joins"] = True  # C may take B's loan, but never the necklace from A
    assert plan(only_c, 25_000, free=True).get("join", {}).get("takes") in (None, ("B",))
    m = demo()
    m["C"].update(payoff=20_400, release_days=2, release_fee=499)
    truth = {(i, q): False for i in m for q in QUESTIONS} | {("A", "takes"): True, ("C", "frees"): True}
    p, asked = ask_all(m, 25_000, truth)
    assert p["cash"] == 9_499
    slow = demo(5)
    slow["C"]["release_days"] = 2
    assert plan(slow, 25_000, free=True)["cash"] == 9_000
    slow["A"]["intake_days"] = 4  # 2 days at C plus 4 at A misses A's 5-day deadline
    assert plan(slow, 25_000, free=True)["pay"].get("A") == 22_500
    print("tests passed")


def household(kind, rng):
    out = {}
    for i in "ABC":
        items = {f"{i}{k}": (rng.randrange(10, 90) * 1000, False) for k in range(rng.randint(1, 2))}
        value = sum(v for v, _ in items.values())
        lo, hi = (0.30, 1.05) if kind == "random" else ((0.20, 0.50) if i == "C" else (0.88, 1.08))
        out[i] = loan(round(value * rng.uniform(lo, hi)), items)
    return out


def simulate(kind, n=1000, seed=7):
    """Households with 3 loans, 1-2 jewels each, 85% limit, at least 2 loans over it."""
    rng, done, close_win, free_win, cuts = random.Random(seed), 0, 0, 0, []
    while done < n:
        h = household(kind, rng)
        if sum(gap(l["owed"], sum(v for v, _ in l["items"].values()), 85) > 0 for l in h.values()) < 2:
            continue
        done += 1
        top = simple_topup(h)
        a, b = plan(h, 10**9)["cash"], plan(h, 10**9, free=True)["cash"]
        assert b <= a <= top
        close_win += a < top
        if b < top:
            free_win += 1
            cuts.append(1 - b / top)
    cuts.sort()
    print(f"{kind:9} n={n} seed={seed}: closing beats top-up {close_win / n:.0%}; "
          f"closing or freeing {free_win / n:.0%}; median cash cut when it wins {cuts[len(cuts) // 2]:.0%}")


if __name__ == "__main__":
    tests()
    for label, p in story():
        print(f"  {label}: {p}")
    for kind in ("random", "stretched"):
        for seed in (7, 8, 9):
            simulate(kind, seed=seed)
