"""Why this plan, and what a no would change, in fixed sentences. The engine works everything out; this only says it. No AI."""
from engine.planner import QUESTIONS, simple_topup
from engine.session import OPEN, YES
from engine.trace import compare, relies_on, slowest, steps, tipping_fee, too_late
from sarvam.wording import plain as shown
from sarvam.wording import rupees

WILL_IT = {"joins": "combine the loans", "takes": "take the extra jewel", "frees": "free one jewel"}
NUMBER = {"payoff": "the amount to close the loan", "release_fee": "its fee to free a jewel", "join_fee": "its fee to combine the loans",
          "release_days": "how many days it needs to return a jewel", "intake_days": "how many days it needs to test a jewel"}


def plain(name):
    """A jewel inside a sentence, however the visitor typed it."""
    return shown(name).lower()


def listed(parts, word="and"):
    *most, last = [*parts] or [""]
    return f"{', '.join(most)} {word} {last}" if most else last


def capital(text):
    return text[:1].upper() + text[1:]


def _shorts(loans, p):
    return {row["loan"]: row["short"] for row in steps(loans, p)["loans"]}


def _count(n):
    return "all three loans" if n == 3 else "both loans" if n == 2 else "the loan"


def why_this(call, p):
    """[{title, text}]: why it was chosen, the next best plan and why not, what could change it, what to check first."""
    r, loans = call.rescue, call.rescue.hoped()
    others, alone = r.others(), simple_topup(r.loans)
    if p["unfixed"]:
        short = _shorts(loans, p)
        why = (f"{rupees(r.cash)} does not cover every loan. This plan leaves the least gold on a loan that stays short, must-keep gold first. "
               f"{capital(call._loans(p['unfixed']))} would stay short by {listed(rupees(short[i]) for i in p['unfixed'])}.")
    else:
        why = f"It covers {_count(len(loans))} " + (f"for {rupees(p['cash'])}, the least cash of every move Midas compared." if p["cash"] else "and takes no cash now.")
        why += f" Paying each loan on its own would take {rupees(alone)}." if alone > p["cash"] else ""
    asked = dict.fromkeys(i for (i, topic), _ in others if topic in ("frees", "joins"))
    change = [f"If the {call.names[i][0]} lender's fee goes above {rupees(tip[1])}, this plan is no longer the best."
              for i in asked if (tip := tipping_fee(loans, r.cash, p, i))]
    change += [watch + "."] if (watch := call._watch(p)) else []
    rows = [("Why this one", why), ("Next best", _next_best(call, p, loans, others)),
            ("What could change it", " ".join(change) or "Any change in what the gold is worth, what you owe or a lender's limit. Midas then does the sums again.")]
    open_ = {(x["loan"], x["topic"]) for x in call.unsettled()}
    if first := next(((key, other) for key, other in reversed(others) if key in open_), None):  # the one whose no hurts most
        (i, topic), other = first
        rows += [("Check first", f"The {call.names[i][0]} lender: will it {WILL_IT[topic]}? "
                  + ("Its yes is not in writing. " if r.said.get((i, topic)) in YES else "It has not said yes. ") + f"Without it, {_takes(call, other, loans)}.")]
    elif call.now[0] == "get_written":
        rows += [("Check first", f"The amount the {call.names[call.now[1]][0]} lender writes down. Pay nothing before it does.")]
    return [{"title": title, "text": text} for title, text in rows]


def _next_best(call, p, loans, others):
    if not others:
        return "With the answers so far, Midas found no other way to pay less."
    other = others[0][1]
    join = other.get("join")
    ways = [f"combining {call._loans(join['takes'])} into {call._loans([join['to']])}"] if join else []
    ways += [f"closing {call._loans([i])}" + (" so that its gold can move" if any(src == i for _, src, _ in other["moves"]) else "") for i in other["close"]]
    ways += [f"moving the {plain(name)} to {call._loans([to])}" for name, src, to in other["moves"]
             if src not in other["close"] and not (join and src in join["takes"])]
    found = compare(p, other, loans)
    why = {"cash": f"That is {rupees(found['more'])} more.", "moves": "That moves more jewels for the same cash.",
           None: "That is just as good, so choose the lender you would rather deal with."}.get(
        found["on"], "That looks cheaper only because it covers fewer loans." if other["cash"] < p["cash"] else "That covers fewer loans.")
    return f"{capital(listed(ways or ['paying each lender in cash']))}. Then {_takes(call, other, loans)}. {why}{_hopes(call, other)}"


def _hopes(call, p):
    """A plan that is not on the page may count on lenders nobody has asked yet."""
    who = dict.fromkeys(i for i, topic in relies_on(p) if topic in QUESTIONS and (i, topic) not in call.rescue.said)
    return f" That counts on a yes from {listed(f'the {call.names[i][0]} lender' for i in who)}, which nobody has asked for yet." if who else ""


def _takes(call, other, loans):
    """ "you would need ₹20,400 and the chain loan would stay short by ₹9,000", for a plan that is not the one on the page."""
    short, who = _shorts(loans, other), "you" if call.own else "the family"
    left = [f"{call._loans([i])} would stay short by {rupees(short[i])}" for i in other["unfixed"]]
    return " and ".join([f"{who} would need {rupees(other['cash'])}" if other["cash"] else f"{who} would need no cash", *left])


# ---- what changes if they say no -------------------------------------------------
def _side(call):
    p, loans = call.rescue.best_plan(), call.rescue.hoped()
    move, known = slowest(loans, p), call.rescue.known
    days = move and {"needed": move["needed"], "left": move["left"], "assumed": (move["from"], "release_days") not in known
                     or (move["loan"], "intake_days") not in known or (move["loan"], "deadline") in call.assumed}
    return {"covered": len(loans) - len(p["unfixed"]), "of": len(loans), "cash": p["cash"], "days": days,
            "moves": [list(m) for m in p["moves"]], "close": list(p["close"])}


def difference(call, twin):
    """The plan now, the plan after the no, and what that means: what it no longer covers first, and the cash only after that."""
    now, then = call.rescue.best_plan(), twin.rescue.best_plan()
    loans, short = twin.rescue.hoped(), _shorts(twin.rescue.hoped(), then)
    lost = [i for i in then["unfixed"] if i not in now["unfixed"]]
    everything = rupees(twin.rescue.screen()["cash_to_fix_all"])
    who = "You" if call.own else "The family"
    out = []
    if lost and then["cash"] < now["cash"]:
        out.append(f"It looks cheaper only because {call._loans(lost)} {'is' if len(lost) == 1 else 'are'} no longer covered. "
                   f"Covering {_count(len(loans))} would take {everything}.")
    out += [f"{capital(call._loans([i]))} would {'be' if i in lost else 'still be'} short by {rupees(short[i])}." for i in then["unfixed"]]
    if lost and then["cash"] >= now["cash"]:
        out.append(f"Covering {_count(len(loans))} would take {everything}.")
    if late := too_late(loans, call.rescue.cash, then):
        out.append(f"There is no time for a better move: it takes {_days(late['needed'])}, and {call._loans([late['loan']])} has {late['left']} left.")
    found = compare(now, then, loans)
    if found["on"] == "cash":
        out.append(f"{who} would need {rupees(found['more'])} more.")
    out += _moves(call, now, then)
    out = out or ["Nothing changes: the cash and the moves stay the same."]
    out += [hopes.strip()] if (hopes := _hopes(twin, then)) else []
    return {"verdict": out, "before": _side(call), "after": _side(twin), "next": _next(twin)}


def _days(n):
    return f"{n} working day{'' if n == 1 else 's'}"


def _moves(call, now, then):
    """Which gold travels now, and which loans are combined or closed for it."""
    was, will = ({name: to for name, _, to in p["moves"]} for p in (now, then))
    join, old = then.get("join"), now.get("join")
    new = join and (old is None or (join["to"], join["takes"]) != (old["to"], old["takes"]))
    out = [f"{capital(call._loans(join['takes']))} would be combined into {call._loans([join['to']])}."] if new else []
    inside = {n for n, src, _ in then["moves"] if new and src in join["takes"]}  # the line above already says where this gold goes
    stays, goes = [plain(n) for n in was if n not in will], [plain(n) for n in will if n not in was and n not in inside]
    if stays and goes:
        out.append(f"The {listed(goes)} would move instead of the {listed(stays)}.")
    elif stays or goes:
        out.append(f"The {listed(stays)} would stay where {'it is' if len(stays) == 1 else 'they are'}." if stays else f"The {listed(goes)} would move too.")
    out += [f"The {plain(n)} would go to {call._loans([to])} instead." for n, to in will.items() if was.get(n, to) != to and n not in inside]
    shut = [i for i in then["close"] if i not in now["close"]]
    return out + ([f"{capital(call._loans(shut))} would be closed."] if shut else [])


def _next(call):
    """Whom to turn to after the no, and what to ask."""
    action, loan, topic, _ = call.now
    lender = f"the {call.names[loan][0]} lender" if loan else ""
    if action in ("ask", "follow_up") and topic in QUESTIONS:
        return f"Ask {lender}{' again' if action == 'follow_up' else ''}: will it {WILL_IT[topic]}?"
    if action in ("get_detail", "unknown"):
        return f"Ask {lender} for {NUMBER[topic]}."
    unfixed = call.rescue.best_plan()["unfixed"]
    if unfixed:
        return f"Ask {listed(f'the {call.names[i][0]} lender' for i in unfixed)} for more time."
    waits = [i for (i, _), a in call.rescue.said.items() if a in OPEN]
    if waits:
        return f"Ask the {call.names[waits[0]][0]} lender whether it has decided."
    return f"Send {lender} its letter, and wait for its reply in writing." if action == "get_written" else "Nobody. Every yes is in writing."
