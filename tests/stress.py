"""Stress test for the Midas reference planner. Standard library only.
Run: uv run python -m tests.stress [families] [seed]

Every family is invented. The percentages describe these made-up families, not real borrowers.
A second, separately written search checks every plan, using exact fractions.
"""
from fractions import Fraction as F
from itertools import product
import random
import sys
from engine.planner import (QUESTIONS, answered, ask_all, band, certainty, demo, loan, needs,
                             next_question, plan, rank, simple_topup)


def family(rng):
    """Two or three loans, 1-2 jewels each, at least one loan short, random lender rules."""
    while True:
        out = {}
        for i in "ABC"[:rng.choice((2, 3, 3))]:
            items = {f"{i}{k}": (rng.randrange(8, 120) * 1000, rng.random() < .25)
                     for k in range(rng.randint(1, 2))}
            value = sum(v for v, _ in items.values())
            owed = round(value * rng.uniform(.25, 1.05))
            names = [f"{j}{k}" for j in "ABC" for k in range(2)]
            refuses = rng.choice(((), (), "*", (rng.choice(names),)))
            out[i] = loan(owed, items, deadline=rng.randint(2, 20),
                          release_fee=rng.choice((0, 0, 250, 499, 1500)),
                          payoff=owed + rng.randint(0, 900), release_days=rng.randint(1, 10),
                          frees=rng.random() < .6, refuses=refuses,
                          joins=rng.random() < .3, join_fee=rng.choice((0, 500, 1500, 3000)),
                          intake_days=rng.randint(1, 4))
        limit = band(sum(l["owed"] for l in out.values()))
        for l in out.values():
            l["limit"] = limit
        if simple_topup(out):
            return out


def value(l):
    return sum(v for v, _ in l["items"].values())


def second_opinion(h, cash):
    """Independent exhaustive search. Each loan is closed, fixed, left, or taken over by one host lender."""
    ids, best = list(h), None
    for host in [None] + [i for i in ids if h[i]["joins"]]:
        for state in product(("closed", "fixed", "left", "taken"), repeat=len(ids)):
            st = dict(zip(ids, state))
            taken = [i for i in ids if st[i] == "taken"]
            if bool(taken) != (host is not None) or (host and st[host] != "fixed"):
                continue
            if any(m for i in taken for _, m in h[i]["items"].values()):
                continue
            if any(h[i]["release_days"] + h[host]["intake_days"] > h[host]["deadline"] for i in taken):
                continue
            debt = {i: h[i]["owed"] for i in ids}
            start = {i: value(h[i]) for i in ids}
            cap = {i: h[i]["limit"] for i in ids}
            if host:
                debt[host] += sum(h[i]["payoff"] for i in taken)
                start[host] += sum(value(h[i]) for i in taken)
                cap[host] = min(cap[host], band(debt[host]))
            short = {i for i in ids if i not in taken and F(debt[i]) > F(cap[i], 100) * start[i]}
            jewels = [(i, n, v, m) for i in ids if i not in taken for n, (v, m) in h[i]["items"].items()]
            places = []
            for src, name, _, must in jewels:
                here = ["home"] if st[src] == "closed" else [src]
                if not must and (st[src] == "closed" or (h[src]["frees"] and src != host)):
                    here += [t for t in short if t != src and st[t] != "closed"
                             and h[t]["deadline"] - h[t]["intake_days"] >= h[src]["release_days"]
                             and h[t]["refuses"] != "*" and name not in h[t]["refuses"]]
                places.append(here)
            for where in product(*places):
                gold = {i: sum(value(h[j]) for j in taken) if i == host else 0 for i in ids}
                left_from, trips = set(), sum(len(h[i]["items"]) for i in taken)
                for (src, _, v, _), to in zip(jewels, where):
                    if to == "home":
                        continue
                    gold[to] += v
                    if to != src:
                        trips += 1
                        if st[src] != "closed":
                            left_from.add(src)
                spend, risk, exposed, ok = (h[host]["join_fee"] if host else 0), 0, 0, True
                for i in ids:
                    if st[i] == "taken":
                        continue
                    if st[i] == "closed":
                        spend += h[i]["payoff"]
                        continue
                    room = F(debt[i]) - F(cap[i], 100) * gold[i]
                    pay = max(0, -((-room.numerator) // room.denominator))
                    if not gold[i]:
                        ok = False
                    elif st[i] == "fixed":
                        spend += pay
                    elif not pay or i in left_from:
                        ok = False
                    else:
                        risk += sum(m for _, m in h[i]["items"].values())
                        exposed += value(h[i])
                spend += sum(h[i]["release_fee"] for i in left_from)
                if ok and spend <= cash:
                    key = (risk, exposed, spend, trips)
                    best = key if best is None or key < best else best
    return best


def audit(h, cash, p):
    """Hard rules that no plan may break."""
    j = p.get("join")
    taken = j["takes"] if j else ()
    gold = {i: dict(l["items"]) for i, l in h.items()}
    spend = j["fee"] if j else 0
    for name, src, to in p["moves"]:
        val, must = gold[src].pop(name)
        assert not must, "moved a must-keep jewel"
        assert h[src]["release_days"] + h[to]["intake_days"] <= h[to]["deadline"], "missed a deadline"
        if src in taken:
            assert to == j["to"] and h[to]["joins"], "combined at a lender that refused"
        else:
            assert src in p["close"] or h[src]["frees"], "used a refused release"
            assert h[to]["refuses"] != "*" and name not in h[to]["refuses"], "used a refused jewel"
        gold[to][name] = (val, must)
    for i, l in h.items():
        if i in taken:
            assert not gold[i], "left gold at a closed loan"
            continue
        if i in p["close"]:
            spend += l["payoff"]
            continue
        host = j and i == j["to"]
        owed = l["owed"] + (sum(h[k]["payoff"] for k in taken) if host else 0)
        cap = min(l["limit"], band(owed)) if host else l["limit"]
        paid = p["pay"].get(i, 0)
        spend += paid + (l["release_fee"] if any(s == i for _, s, _ in p["moves"]) else 0)
        inside = F(owed - paid) <= F(cap, 100) * sum(v for v, _ in gold[i].values())
        assert inside != (i in p["unfixed"]), "wrong claim about a loan"
    assert spend == p["cash"] <= cash, "cash does not add up"
    if needs(p, h):
        assert certainty(p, h, set()) != "lender_confirmed", "claimed a yes nobody gave"


def changes():
    """Meena's plan after things change in the middle of the rescue. Cash is 25,000 unless stated."""
    def meena(**c):
        h = demo()
        h["C"].update(payoff=20_400, release_days=2, release_fee=499, **c)
        h["B"]["refuses"] = "*"
        return h
    show = lambda t, h, cash=25_000: print(f"  {t}: ", plan(h, cash, free=True))
    show("agreed plan", meena())
    h = meena(); h["C"]["release_fee"] = 1_999
    show("C raises the release fee to 1,999", h)
    h = meena(); h["C"]["items"]["bangle1"] = h["C"]["items"]["bangle2"] = (25_000, False)
    show("the bangle is valued at 25,000, not 30,000", h)
    show("her cash falls to 8,000", meena(), 8_000)
    h = meena(); h["A"]["deadline"] = 1
    show("A's deadline is now tomorrow", h)
    show("C withdraws its yes", meena(frees=False))


def main(n=1000, seed=11):
    rng = random.Random(seed)
    stuck = no_join = all_join = moved = backup = 0
    asked = []
    for _ in range(n):
        h = family(rng)
        top = simple_topup(h)
        cash = round(top * rng.uniform(.2, 1.3))
        p = plan(h, cash, free=True)
        audit(h, cash, p)
        assert rank(p, h) == second_opinion(h, cash), (h, cash, rank(p, h), second_opinion(h, cash))
        if cash < top:
            stuck += 1
            for flag in (False, True):
                g = {i: dict(l, joins=flag) for i, l in h.items()}
                q = plan(g, cash, free=True)
                audit(g, cash, q)
                if flag:
                    all_join += not q["unfixed"]
                else:
                    no_join += not q["unfixed"]
        if p["moves"] and "join" not in p:  # the new lender rejects the first jewel at the counter
            moved += 1
            name, _, to = p["moves"][0]
            r = h[to]["refuses"]
            h[to]["refuses"] = "*" if r == "*" else tuple(r) + (name,)
            q = plan(h, cash, free=True)
            audit(h, cash, q)
            assert rank(q, h) == second_opinion(h, cash)
            backup += not q["unfixed"]
        # the question picker must settle on the plan you would get by knowing every answer
        truth = {(i, q): rng.random() < .5 for i in h for q in QUESTIONS}
        got, used = ask_all(h, cash, truth)
        full = plan(answered(h, truth, False), cash, free=True)
        assert rank(got, h) == rank(full, h), "picker stopped too early"
        asked.append((len(used), len(truth)))
    print(f"{n} made-up families, seed {seed}: every plan matched the second search and broke no rule")
    print(f"  could not afford every top-up: {stuck}. Fully rescued if no lender combines: {no_join / stuck:.0%}; "
          f"if every lender would combine: {all_join / stuck:.0%}")
    print(f"  plans that moved a jewel: {moved}; full rescue still left after the new lender rejects it: {backup / moved:.0%}")
    print(f"  picker reached the right plan every time, asking {sum(a for a, _ in asked) / n:.1f} of "
          f"{sum(b for _, b in asked) / n:.1f} yes-or-no questions on average")


if __name__ == "__main__":
    main(*map(int, sys.argv[1:]))
    if len(sys.argv) == 1:
        print("Meena, when things change:")
        changes()
