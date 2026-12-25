"""Midas reference session: lender answers in, next step out. Standard library only.

Run: uv run python -m engine.session
This is the logic between "Sarvam understood the lender" and "Midas asks the next question".
No AI and no network here. Every lender and amount is invented.
"""
import re
from engine.planner import QUESTIONS, demo, gap, needs, next_question, plan, rank, simple_topup

YES, OPEN, NO = {"yes", "yes_if"}, {"needs_approval", "unclear"}, {"no"}
NUMBERS = {"payoff", "release_fee", "release_days", "intake_days", "join_fee"}  # stored on the loan
HARSHER = ["yes", "yes_if", "unclear", "needs_approval", "no"]  # later = less favourable
COST_OF = {"release_fee": "frees", "join_fee": "joins"}  # fee -> the yes that depends on it
WORSE = max  # for every number above, the larger value is the worse one for the family

UNITS = {w: n for n, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
    "sixteen seventeen eighteen nineteen".split())}
TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
SCALES = {"hundred": 100, "thousand": 1_000, "hazaar": 1_000, "hazar": 1_000, "lakh": 100_000}


def heard_numbers(text):
    """Every amount said in digits or English number words. Used only to double-check the AI."""
    text = text.lower().replace("-", " ")
    found = [int(m.replace(",", "")) for m in re.findall(r"\d[\d,]*", text)]
    total, part, seen, pair = 0, 0, False, []
    for w in re.findall(r"[a-z]+", text) + ["."]:
        if w in UNITS or w in TENS:
            n = UNITS.get(w, TENS.get(w))
            pair.append(n)
            part, seen = part + n, True
        elif w in SCALES and seen:
            if SCALES[w] == 100:
                part *= 100
            else:
                total, part = total + part * SCALES[w], 0
            pair = []
        elif w == "and" and seen:
            continue
        elif seen:
            # "four ninety nine" = 499 and "nineteen ninety nine" = 1999
            if len(pair) >= 2 and not total and pair[0] < 20 and pair[1] >= 20:
                part = pair[0] * 100 + sum(pair[1:])
            found.append(total + part)
            total, part, seen, pair = 0, 0, False, []
    return found


def unique_names(loans):
    """Two loans may both list a "ring". Rename the later one "ring (B)" so no gold is lost."""
    used, out = set(), {}
    for i, l in loans.items():
        items = {}
        for name, v in l["items"].items():
            new, n = name, 1
            while new in used:
                new, n = f"{name} ({i})" if n == 1 else f"{name} ({i}{n})", n + 1
            used.add(new)
            items[new] = v
        out[i] = dict(l, items=items)
    return out


class Rescue:
    def __init__(self, loans, cash):
        self.loans, self.cash = unique_names(loans), cash
        self.unpriced = {}   # (loan, question) -> the yes set aside because its fee was never settled
        self.said = {}       # (loan, question) -> last answer label
        self.known = set()   # (loan, number) facts heard and accepted
        self.followed = set()
        self.written = set()  # items of needs() confirmed in writing
        self.log = []

    # ---- answers in -------------------------------------------------------
    def doubts(self, loan, fact, transcript=""):
        """Reasons to read a number back again before using it. Empty list = fine."""
        topic, n = fact["topic"], fact.get("amount")
        out = []
        if topic not in NUMBERS or n is None:
            return out
        if n < 0:
            return ["the amount is below zero"]
        if topic in {"payoff", "release_fee", "join_fee"}:
            # small numbers are usually counts: "one bangle is fine, fee paanch sau"
            heard = [x for x in heard_numbers(transcript) if x >= 10]
            if heard and n not in heard:
                out.append("the words and the number do not match")
        if topic == "payoff" and n < self.loans[loan]["owed"]:
            out.append("closing amount is lower than the debt")
        if topic == "payoff" and n > self.loans[loan]["owed"] * 1.25:
            out.append("closing amount is far above the debt")
        if topic == "release_fee" and n > simple_topup(self.loans):
            out.append("fee is bigger than the cash it could save")
        return out

    def hear(self, loan, facts, transcript=""):
        """Apply accepted facts. Returns the doubts; doubted facts are NOT applied."""
        problems, now = [], {}
        for f in facts:
            why = self.doubts(loan, f, transcript)
            if why:
                problems.append((f, why))
                continue
            topic = f["topic"]
            before = self.said.get((loan, topic)), self.loans[loan]
            if topic in QUESTIONS:
                a = f["answer"] if f["answer"] in HARSHER else "unclear"  # "info" is not an answer
                a = max(a, now.get(topic, a), key=HARSHER.index)          # same topic twice: the worse one
                if self.said.get((loan, topic)) == "no" and not f.get("written"):
                    a = "no"  # a clear no stands until it changes in writing (or the turn is undone)
                now[topic] = self.said[loan, topic] = a
                self.unpriced.pop((loan, topic), None)
            elif topic in NUMBERS and f.get("amount") is not None:
                old = self.loans[loan][topic] if (loan, topic) in self.known else None
                new = f["amount"]
                keep = new if old is None or f.get("written") else WORSE(old, new)
                self.loans[loan] = dict(self.loans[loan], **{topic: keep})
                self.known.add((loan, topic))
                yes = self.unpriced.pop((loan, COST_OF.get(topic)), None)
                if yes:
                    self.said[loan, COST_OF[topic]] = yes
            if before != (self.said.get((loan, topic)), self.loans[loan]) and not f.get("written"):
                self.written = {w for w in self.written if w[1] != loan}  # it confirmed the old terms
            self.log.append((loan, f))
        return problems

    def not_heard(self):
        """(loan, topic, what) the best plan depends on but nobody has said yet. The page must show
        these beside the cash figure ("₹9,000 plus C's fee"), because the plan counts them as zero."""
        ask = {"payoff quote": ["payoff"], "release date": ["release_days"],
               "part-release terms": ["release_fee", "release_days"], "written refinance offer": ["join_fee"]}
        out = [(loan, t, what) for what, loan in sorted(needs(self.best_plan(), self.loans))
               for t in ask.get(what, []) if (loan, t) not in self.known]
        return sorted(out, key=lambda row: row[1] not in COST_OF)  # price a yes before anything else

    def cannot_price(self, loan, topic):
        """The fee could not be settled after two tries: stop counting on the yes it belongs to."""
        key = loan, COST_OF.get(topic)  # only a fee has a yes behind it; other numbers change nothing
        if self.said.get(key) in YES:
            self.unpriced[key] = self.said[key]
            self.said[key] = "unclear"
            self.followed.add(key)

    # ---- what to do next --------------------------------------------------
    def answers(self, hope_open=False):
        """Yes/no view for the planner. An open answer counts as no until it is settled."""
        return {k: a in YES or (hope_open and a in OPEN) for k, a in self.said.items()}

    def best(self, cash=None, **kw):
        """Best plan if every unasked question gets a yes and every open one a no."""
        return next_question(self.loans, self.cash if cash is None else cash, self.answers(**kw))[1]

    def best_plan(self):
        return next_question(self.loans, self.cash, self.answers())[1]

    def screen(self):
        full = self.best(cash=10**9)
        return {"cash_now": self.best()["cash"], "unfixed": self.best()["unfixed"],
                "cash_to_fix_all": full["cash"]}

    def next(self):
        """(action, loan, topic, reason). Actions: ask, follow_up, get_detail, get_written, ready."""
        q, hope, table = next_question(self.loans, self.cash, self.answers())
        if q:
            no = table[0][1]
            return "ask", q[0], q[1], (hope["cash"], no["cash"], no["unfixed"])
        now = rank(hope, self.loans)
        for key, a in self.said.items():
            if a in OPEN and key not in self.followed:
                if_yes = plan(self._with(key), self.cash, free=True)
                if rank(if_yes, self.loans) < now:
                    return "follow_up", *key, (hope["cash"], if_yes["cash"], if_yes["unfixed"])
        for loan, topic, what in self.not_heard():
            return "get_detail", loan, topic, what
        left = sorted(needs(hope, self.loans) - self.written)
        return ("get_written", left[0][1], left[0][0], len(left)) if left else ("ready", None, None, None)

    def _with(self, key):
        say = {**self.answers(), key: True}
        return {i: dict(l, joins=say.get((i, "joins"), False), frees=say.get((i, "frees"), False),
                        refuses=l["refuses"] if say.get((i, "takes"), False) else "*")
                for i, l in self.loans.items()}

    def asked_again(self, loan, topic):
        self.followed.add((loan, topic))

    def status(self):
        if any(a in OPEN for a in self.said.values()):
            return "waiting_for_manager"
        if self.best()["unfixed"]:
            return "partly_fixed"
        # "rescue_confirmed" comes later, only after the new lender tests the jewel
        return "ready_to_start" if self.next()[0] == "ready" else "estimate"


def lowest_value(owed, gold, limit, cash=0):
    """Lowest value the new lender may put on the moved jewel if the family adds `cash`."""
    need = (owed - cash) * 100 - limit * gold
    return max(0, -(-need // limit))


def family_cover(loans):
    owed = sum(l["owed"] for l in loans.values())
    gold = sum(v for l in loans.values() for v, _ in l["items"].values())
    return gold * next(iter(loans.values()))["limit"] // 100 - owed


def fact(topic, answer="info", amount=None, **kw):
    return {"topic": topic, "answer": answer, "amount": amount, **kw}


def until_c_answers():
    """The demo up to the moment Midas calls lender C back."""
    r = Rescue(demo(), 25_000)
    assert simple_topup(r.loans) == 31_500 and family_cover(r.loans) == -500
    assert r.next()[:3] == ("ask", "A", "joins") and r.screen()["cash_now"] == 500
    r.hear("A", [fact("joins", "no")])
    assert r.next()[:3] == ("ask", "A", "takes") and r.screen()["cash_now"] == 9_000
    r.hear("A", [fact("takes", "yes_if")])
    assert r.next()[:3] == ("ask", "C", "frees") and r.screen()["cash_now"] == 9_000
    text = "Doosre loans nahi lete. Normally loan close karna padta hai, twenty thousand four hundred. Manager se poochna hoga."
    assert r.hear("C", [fact("joins", "no"), fact("payoff", amount=20_400), fact("release_days", amount=2),
                        fact("frees", "needs_approval")], text) == []
    assert r.next()[:3] == ("ask", "B", "takes") and r.screen()["cash_now"] == 20_400
    r.hear("B", [fact("takes", "no"), fact("joins", "no")])
    s = r.screen()
    assert s == {"cash_now": 20_400, "unfixed": ("B",), "cash_to_fix_all": 29_400}
    assert r.next()[:3] == ("follow_up", "C", "frees")
    r.asked_again("C", "frees")
    return r


def tests():
    r = until_c_answers()
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499)], "Haan, fee four ninety nine rupees")
    assert r.screen()["cash_now"] == 9_499 and r.best()["unfixed"] == () and family_cover(r.loans) == -500
    assert r.next()[0] == "get_written" and r.status() == "estimate"
    r.written |= needs(r.best(), r.loans)
    assert r.status() == "ready_to_start"

    r = until_c_answers()  # judge: new fee
    assert r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=1_999)], "fee nineteen ninety nine hogi") == []
    assert r.screen()["cash_now"] == 10_999
    r = until_c_answers()  # judge: clear no
    r.hear("C", [fact("frees", "no")])
    assert r.screen()["cash_now"] == 20_400 and r.status() == "partly_fixed" and r.next()[0] != "follow_up"
    r = until_c_answers()  # judge: still has to ask. Midas has followed up once and does not push again
    r.hear("C", [fact("frees", "needs_approval")])
    assert r.next()[0] != "follow_up" and r.screen()["cash_now"] == 20_400
    assert r.status() == "waiting_for_manager"

    r = Rescue(demo(), 25_000)  # numbers that must be read back
    assert r.hear("C", [fact("payoff", amount=2_400)], "twenty thousand four hundred")
    assert r.hear("C", [fact("payoff", amount=18_000)], "18,000")
    assert ("C", "payoff") not in r.known
    r.hear("C", [fact("release_fee", amount=499)])
    r.hear("C", [fact("release_fee", amount=300)])
    assert r.loans["C"]["release_fee"] == 499  # two spoken answers: keep the worse one
    r.hear("C", [fact("release_fee", amount=300, written=True)])
    assert r.loans["C"]["release_fee"] == 300

    r = until_c_answers()  # a yes without its fee: the page must say so, and may not keep it for ever
    r.hear("C", [fact("frees", "yes")])
    assert r.screen()["cash_now"] == 9_000 and r.not_heard() == [("C", "release_fee", "part-release terms")]
    r.cannot_price("C", "release_fee")
    assert r.said["C", "frees"] == "unclear" and r.screen()["cash_now"] == 20_400
    assert r.next()[0] != "follow_up" and r.status() == "waiting_for_manager"
    r.hear("C", [fact("release_fee", amount=499)])  # typed later
    assert r.said["C", "frees"] == "yes" and r.screen()["cash_now"] == 9_499

    r = until_c_answers()  # a no stands, "info" is not an answer, and the worse of two answers counts
    r.hear("C", [fact("frees", "no")])
    r.hear("C", [fact("frees", "yes")])
    assert r.said["C", "frees"] == "no"
    r.hear("C", [fact("frees", "yes", written=True)])
    assert r.said["C", "frees"] == "yes"
    r = Rescue(demo(), 25_000)
    r.hear("A", [fact("joins", "info"), fact("takes", "needs_approval"), fact("takes", "yes")])
    assert r.said == {("A", "joins"): "unclear", ("A", "takes"): "needs_approval"}
    assert not r.doubts("C", fact("release_fee", amount=500), "Yes, one bangle is fine, fee paanch sau")

    twins = demo()  # two loans list a jewel with the same name
    twins["B"]["items"] = {"bangle1": (60_000, False)}
    same = Rescue(twins, 25_000)
    assert list(same.loans["C"]["items"]) == ["bangle1 (C)", "bangle2"] and same.screen()["cash_now"] == 500

    r = Rescue(demo(), 25_000)  # a combining offer has a fee too
    r.hear("A", [fact("joins", "yes")])
    assert r.next()[:3] == ("get_detail", "A", "join_fee")  # while Midas is still talking to A
    r.cannot_price("B", "payoff")
    assert r.said == {("A", "joins"): "yes"}

    assert heard_numbers("20,400 rupees") == [20_400]
    assert heard_numbers("twenty thousand four hundred hai") == [20_400]
    assert heard_numbers("four ninety-nine rupees") == [499]
    assert heard_numbers("nineteen ninety nine") == [1_999]
    assert heard_numbers("one lakh twenty seven thousand five hundred") == [127_500]
    assert heard_numbers("two days") == [2]
    assert lowest_value(150_000, 150_000, 85) == 26_471
    assert lowest_value(150_000, 150_000, 85, 15_501) == 8_235
    print("session tests passed")


if __name__ == "__main__":
    tests()
