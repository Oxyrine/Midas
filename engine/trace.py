"""Explains a plan the planner made. It changes no plan: it adds the same sums up again, loan by loan, and asks the
planner what it would have done without each thing the plan relies on. Standard library only.

`loans` is always the loans as the plan saw them: engine.planner.answered(loans, answers, True).
"""
from engine.planner import band, gap, plan, rank

FEE = {"frees": "release_fee", "joins": "join_fee"}


def steps(loans, p):
    """{"loans": what each loan holds, may owe, owes and lacks once the gold has moved; "parts": what the cash is made of}."""
    join, moved, rows, parts = p.get("join"), {name: to for name, _, to in p["moves"]}, [], []
    taken = join["takes"] if join else ()
    where = {name: (moved.get(name, i), value) for i, l in loans.items() for name, (value, _) in l["items"].items()
             if name in moved or i not in p["close"]}
    for i, l in loans.items():
        if i in taken:
            continue
        if i in p["close"]:
            rows.append({"loan": i, "closed": True, "items": [], "gold": 0, "limit": l["limit"], "may_owe": 0, "owed": l["payoff"],
                         "short": 0, "pay": 0})
            parts.append({"kind": "close", "loan": i, "amount": l["payoff"]})
            continue
        host = join and i == join["to"]
        items = [{"name": n, "value": v} for n, (at, v) in where.items() if at == i]
        owed, limit = (join["new_loan"], min(l["limit"], band(join["new_loan"]))) if host else (l["owed"], l["limit"])
        gold = sum(j["value"] for j in items)
        rows.append({"loan": i, "closed": False, "items": items, "gold": gold, "limit": limit, "may_owe": limit * gold // 100,
                     "owed": owed, "short": gap(owed, gold, limit), "pay": p["pay"].get(i, 0)})
        if i in p["pay"]:
            parts.append({"kind": "pay", "loan": i, "amount": p["pay"][i]})
    parts += [{"kind": "release_fee", "loan": i, "amount": loans[i]["release_fee"]} for i, topic in relies_on(p) if topic == "frees"]
    parts += [{"kind": "join_fee", "loan": join["to"], "amount": join["fee"]}] if join else []
    return {"loans": rows, "parts": parts}


def relies_on(p):
    """[(loan, topic)]: each yes the plan counts on ("joins", "takes", "frees") and each loan it closes ("close")."""
    join = p.get("join")
    taken = join["takes"] if join else ()
    out = [(join["to"], "joins")] if join else []
    out += [(i, "close") for i in p["close"]]
    for _, src, to in p["moves"]:
        if src not in taken:
            out += [(to, "takes")] + ([(src, "frees")] if src not in p["close"] else [])
    return list(dict.fromkeys(out))


def without(loans, key):
    """The same loans once this lender says no, or once closing this loan is ruled out."""
    i, topic = key
    no = {"joins": {"joins": False}, "frees": {"frees": False}, "takes": {"refuses": "*"}, "close": {"payoff": 10**12}}[topic]
    return {**loans, i: dict(loans[i], **no)}


def alternatives(loans, cash, p):
    """[((loan, topic), the best plan without it)], best plan first. The first is the next best, the last hurts most."""
    out = [(key, plan(without(loans, key), cash, free=True)) for key in relies_on(p)]
    return sorted(out, key=lambda row: rank(row[1], loans))


def compare(p, other, loans):
    """What decides between two plans, in the planner's own order, what each has of it, and how much more the other has. on: None when they are equally good."""
    for on, a, b in zip(("must_keep", "gold", "cash", "moves"), rank(p, loans), rank(other, loans)):
        if a != b:
            return {"on": on, "this": a, "other": b, "more": b - a}
    return {"on": None, "this": 0, "other": 0, "more": 0}


def tipping_fee(loans, cash, p, i):
    """(which fee, the most lender i may charge before another plan is better), or None if the plan pays it no fee.
    Every plan that uses this lender's yes pays the same fee, so only the best plan without that yes can overtake."""
    topic = next((t for x, t in relies_on(p) if x == i and t in FEE), None)
    if topic is None:
        return None
    other, fee = plan(without(loans, (i, topic)), cash, free=True), FEE[topic]
    most = min(other["cash"], cash) if rank(other, loans)[:2] == rank(p, loans)[:2] else cash
    return fee, loans[i][fee] + most - p["cash"]


def slowest(loans, p):
    """The jewel move with the least time to spare: working days it takes, and working days left at the lender it goes to."""
    rows = [{"loan": to, "from": src, "needed": loans[src]["release_days"] + loans[to]["intake_days"], "left": loans[to]["deadline"]}
            for _, src, to in p["moves"]]
    return min(rows, key=lambda x: x["left"] - x["needed"], default=None)


def too_late(loans, cash, p):
    """The move that would make a better plan if there were time for it. None: time is not what stands in the way."""
    ideal = plan({i: dict(l, deadline=10**6) for i, l in loans.items()}, cash, free=True)
    if rank(ideal, loans) >= rank(p, loans):
        return None
    move = slowest(loans, ideal)
    return move if move and move["left"] < move["needed"] else None


def odd(value, owed, demand):
    """Which figure on a notice looks as if a digit slipped, or None. A lender lends less than the gold is worth."""
    if owed and demand and demand > owed:
        return "demand"
    if value and owed and owed >= 3 * value:
        return "owed"
    if value and owed and value >= 8 * owed:
        return "gold_value"
    return None
