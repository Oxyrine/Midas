"""Does Midas decide better than simpler methods? The same made-up families, cash and lender answers go to all three. Free, no AI.

Run: uv run python -X utf8 scripts/baseline.py [families] [seed]

alone   pay each loan's shortfall on its own, nothing else: loans with must-keep gold first, then the smallest shortfall.
share   move spare gold greedily: the shortest loan first, the best-fitting spare jewel first, then pay what is left as above.
        It respects refusals, fees, deadlines and must-keep gold, and takes a jewel only when that saves more than its fee.
Midas   engine/planner.py, which tries every option.

Midas searches everything these two can do, so it can never lose on its own ranking. What is worth knowing is by how much it
wins, what that costs in jewel moves and lenders to ask, and how easily its plans break. These families are not real borrowers."""
import random
import sys
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from engine.planner import gap, plan, rank, simple_topup
from engine.trace import relies_on
from tests.stress import family

GONE = 5  # percent less that a lender may value the gold at


def short(loans, held):
    return {i: gap(l["owed"], sum(held[i].values()), l["limit"]) for i, l in loans.items()}


def pay_up(loans, held, cash, spent, moves):
    """Pays the shortfalls that the cash still covers and leaves the rest."""
    need, pay, left = short(loans, held), {}, []
    order = sorted((i for i in need if need[i]), key=lambda i: (not any(m for _, m in loans[i]["items"].values()), need[i]))
    for i in order:
        if spent + need[i] <= cash:
            pay[i] = need[i]
            spent += need[i]
        else:
            left.append(i)
    return {"cash": spent, "close": (), "moves": moves, "pay": pay, "unfixed": tuple(left)}


def alone(loans, cash):
    return pay_up(loans, {i: {n: v for n, (v, _) in l["items"].items()} for i, l in loans.items()}, cash, 0, [])


def share(loans, cash):
    held = {i: {n: v for n, (v, _) in l["items"].items()} for i, l in loans.items()}
    moves, sources = [], set()
    for to in sorted(loans, key=lambda i: -short(loans, held)[i]):
        while lack := short(loans, held)[to]:
            options = []
            for src, l in loans.items():
                late = l["release_days"] + loans[to]["intake_days"] > loans[to]["deadline"]
                if src == to or not l["frees"] or late or short(loans, held)[src]:
                    continue
                fee = 0 if src in sources else l["release_fee"]
                for name, value in held[src].items():
                    rest = {n: v for n, v in held[src].items() if n != name}
                    if (name in l["items"] and not l["items"][name][1] and rest and not gap(l["owed"], sum(rest.values()), l["limit"])
                            and loans[to]["refuses"] != "*" and name not in loans[to]["refuses"]):
                        after = gap(loans[to]["owed"], sum(held[to].values()) + value, loans[to]["limit"])
                        if lack - after > fee and sum(l["release_fee"] for i, l in loans.items() if i in sources) + fee <= cash:
                            options.append((after + fee, value, src, name))
            if not options:
                break
            _, value, src, name = min(options)
            del held[src][name]
            held[to][name] = value
            moves.append((name, src, to))
            sources.add(src)
    done = pay_up(loans, held, cash, sum(loans[i]["release_fee"] for i in sources), moves)
    simple = alone(loans, cash)  # nobody would hand gold around to end up worse than by just paying
    return done if rank(done, loans) <= rank(simple, loans) else simple


def breaks(loans, p):
    """Whether a loan the plan calls covered falls short once a lender values a jewel it newly takes GONE% lower."""
    if not p["moves"]:
        return False
    joined = p.get("join")
    for to in {to for _, _, to in p["moves"]} - set(p["unfixed"]):
        new = {n for n, _, t in p["moves"] if t == to}
        kept = [v * 100 for i, l in loans.items() for n, (v, _) in l["items"].items()
                if i == to and not any(n == m and s == to for m, s, _ in p["moves"])]
        gold = sum(kept) + sum(v * (100 - GONE) for l in loans.values() for n, (v, _) in l["items"].items() if n in new)
        owed = joined["new_loan"] if joined and joined["to"] == to else loans[to]["owed"]
        limit = min(loans[to]["limit"], 85 if owed <= 250_000 else 80 if owed <= 500_000 else 75)
        if (owed - p["pay"].get(to, 0)) * 10_000 > limit * gold:
            return True
    return False


def compare(n=1000, seed=11):
    rng, rows = random.Random(seed), []
    for _ in range(n):
        loans = family(rng)
        cash = round(simple_topup(loans) * rng.uniform(.2, 1.3))
        plans = {"alone": alone(loans, cash), "share": share(loans, cash), "Midas": plan(loans, cash, free=True)}
        rows.append((loans, {k: p | {"rank": rank(p, loans), "ask": len({i for i, _ in relies_on(p)}), "breaks": breaks(loans, p)}
                             for k, p in plans.items()}))
        assert rows[-1][1]["Midas"]["rank"] <= min(rows[-1][1][k]["rank"] for k in ("alone", "share")), "a simple method beat the search"
    return rows


def report(rows):
    n, names, per = len(rows), ("alone", "share", "Midas"), lambda k: [p[k] for _, p in rows]
    share_of = lambda k, test: f"{sum(map(test, per(k))) / n:.0%}"
    both = [p for _, p in rows if not any(p[k]["unfixed"] for k in names)]
    lines = [f"| {n} made-up families | Pay each alone | Simple sharing | Midas |", "| --- | --- | --- | --- |"]
    row = lambda title, f: lines.append(f"| {title} | " + " | ".join(str(f(k)) for k in names) + " |")
    row("Every loan covered", lambda k: share_of(k, lambda p: not p["unfixed"]))
    row("Loans left short, in all", lambda k: sum(len(p["unfixed"]) for p in per(k)))
    row("Must-keep jewels on a loan left short", lambda k: sum(p["rank"][0] for p in per(k)))
    row(f"Median cash, in the {len(both)} families all three cover fully", lambda k: f"₹{round(median(p[k]['cash'] for p in both)):,}")
    row("Average jewel moves", lambda k: f"{sum(len(p['moves']) for p in per(k)) / n:.2f}")
    row("Average lenders whose yes or closing amount it needs", lambda k: f"{sum(p['ask'] for p in per(k)) / n:.2f}")
    row(f"Plans that break if a new lender values the jewel {GONE}% lower", lambda k: share_of(k, lambda p: p["breaks"]))
    m = [(p["Midas"], p["share"], p["alone"]) for _, p in rows]
    fixes_more = sum(len(a["unfixed"]) < min(len(b["unfixed"]), len(c["unfixed"])) for a, b, c in m)
    count = lambda text, test: lines.append(f"| {text} | {sum(map(test, m))} |")
    lines += ["", "| Where Midas is no better, or worse | Families |", "| --- | --- |"]
    count("Same result as paying each alone", lambda x: x[0]["rank"] == x[2]["rank"])
    count("Same result as simple sharing, but better than paying each alone", lambda x: x[0]["rank"] == x[1]["rank"] != x[2]["rank"])
    count("Not every loan covered by any method", lambda x: all(p["unfixed"] for p in x))
    count("Asks more lenders than simple sharing", lambda x: x[0]["ask"] > x[1]["ask"])
    count("Moves more jewels than simple sharing", lambda x: len(x[0]["moves"]) > len(x[1]["moves"]))
    count("Spends more cash than simple sharing, because it protects more gold", lambda x: x[0]["cash"] > x[1]["cash"])
    count("Leaves more loans short than simple sharing, because it puts must-keep gold and the larger amount of gold first",
          lambda x: len(x[0]["unfixed"]) > len(x[1]["unfixed"]))
    count("Would break at a value 5% lower where simple sharing would not", lambda x: x[0]["breaks"] and not x[1]["breaks"])
    lines += ["", f"Midas covers more loans than both other methods in {fixes_more} of {n} families."]
    return lines


if __name__ == "__main__":
    args = [int(a) for a in sys.argv[1:]] + [1000, 11][len(sys.argv) - 1:]
    print("\n".join(report(compare(*args))))
