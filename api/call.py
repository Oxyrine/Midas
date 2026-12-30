"""One conversation: whose turn it is, which amounts still wait for a yes, and what the page shows. No AI and no network.

Every rupee figure comes from engine/. This file only decides what happens next.
"""
import copy
import json
from collections import deque
from functools import wraps
from pathlib import Path

from api import explain
from api.models import CONDITION
from engine.planner import QUESTIONS, answered, band, demo, needs, next_question, simple_topup
from engine.session import COST_OF, NUMBERS, OPEN, YES, Rescue, family_cover, lowest_value
from engine.trace import alternatives, steps
from sarvam.wording import (
    ALL,
    ASIDE,
    ASIDE_ENGLISH,
    ASK,
    ASK_ENGLISH,
    ENGLISH,
    OBJECTS,
    OWN,
    PLAIN,
    TAMIL,
    TELL,
    amount_words,
    jewel,
    loan_names,
    read_back,
    rupees,
)

LINES = json.loads((Path(__file__).parent.parent / "data/lines.json").read_text(encoding="utf-8"))
RUPEES = {"payoff", "release_fee", "join_fee"}  # read back digit by digit; days go straight to Meena
MOST = 10_000_000  # ₹1 crore. Anything larger was misheard, and the planner counts on sums below 10**9
PAPERS = {  # a paper: the yes it rests on, {what it says: the number that is}, and which of those it must say
    "accept": ("takes", {"value": "value", "days": "intake_days"}, ()),
    "part-release terms": ("frees", {"amount": "release_fee", "days": "release_days"}, ("amount", "days")),
    "written refinance offer": ("joins", {"amount": "join_fee", "days": "intake_days"}, ("amount",)),
    "release date": (None, {"days": "release_days"}, ("days",)),
    "payoff quote": (None, {"amount": "payoff"}, ("amount",)),
    "exact amount due": (None, {"amount": "due"}, ("amount",)),
    "more time": (None, {"days": "deadline"}, ("days",))}
STATES = ["unknown", "pending", "said", "written"]  # of a condition, the least settled first
TRIES = 2
ASIDES = 2  # the same kind of reply to one question. After that the buttons open too


class NotNow(ValueError):
    """This move does not fit the moment. Nothing was changed."""


def change(*phases):
    """A public move: allowed only in these phases, undone if it fails, and undoable if it works."""
    def wrap(move):
        @wraps(move)
        def run(self, *args, **kw):
            if self.phase not in phases:
                raise NotNow(f"{move.__name__} is not possible now")
            before = self._copy()
            try:
                self.fallback = None
                move(self, *args, **kw)
            except Exception:
                self.__dict__.update(before)
                raise
            self.past.append(before)
            self.step += 1
        return run
    return wrap


class Desk(Rescue):
    """Rescue that remembers its last few plans. The page asks for the same one many times, and with nine jewels each takes 0.15 s."""
    def _once(self, make, *key):
        memo, key = self.__dict__.setdefault("memo", {}), repr((self.loans, self.said, *key))
        if key not in memo:
            if len(memo) > 8:
                memo.clear()
            memo[key] = make()
        return memo[key]

    def best(self, cash=None, **kw):
        return self._once(lambda: super(Desk, self).best(cash, **kw), "best", self.cash if cash is None else cash, kw)

    def best_plan(self):
        return self.best()

    def hoped(self):
        """The loans as best_plan() saw them."""
        return answered(self.loans, self.answers(), True)

    def others(self):
        """The best plan without each yes this one counts on, best first."""
        return self._once(lambda: alternatives(self.hoped(), self.cash, self.best_plan()), "others", self.cash)

    def next(self):
        return self._once(super().next, "next", sorted(self.known), sorted(self.followed), sorted(self.written))


class Call:
    def __init__(self, start="meena"):
        self.step, self.past = 0, deque(maxlen=60)
        self._begin(demo(), 25_000)
        if start == "judge":  # the demo, played up to Midas's second question to C
            self.go()
            rehearse(self, LINES["demo"][:4])
            self._start_here()

    def _begin(self, loans, cash, own=False, ask_in="hi-IN", assumed=(), language="en-IN"):
        """ask_in: one language for every lender, or {loan: language}. language: the visitor's. The sample family's are fixed."""
        self.own = own                          # the visitor's loans. They ask each lender and tell Midas the answer
        self.ask_in = {i: "hi-IN" if not own else ask_in if isinstance(ask_in, str) else ask_in[i] for i in loans}
        self.language = language if own else "ta-IN"
        self.rescue, self.names = Desk(loans, cash), loan_names(loans, self.language)
        self.phase, self.loan, self.topic, self.fallback = "start", None, None, None
        self.waiting, self.count = [], 0        # amounts nobody has accepted yet
        self.tries, self.gave_up = {}, set()    # (loan, number)
        self.asides, self.told = {}, None       # (phase, loan, topic, kind) -> how many so far; what Meena was last told and asked
        self.due = {}                           # loan: the amount to pay when its lender confirmed it
        self.quoted = {}                        # loan: an amount its lender wrote that the plan can't use
        self.extended = set()                   # loans whose lender gave more time in writing
        self.priced = set()                     # jewels whose value a lender wrote
        self.assumed = set(assumed)             # (loan, "limit" or "deadline") nobody typed
        self.again = []                         # what an edit made out of date: [(loan, topic)] to ask once more
        self.conditions = {}                    # (loan, question): what a "yes, if" hangs on, or None if nobody said. It stays after a yes or a no
        self.quiet = None                       # how long the log was when somebody last said nothing
        self.open = self.refused = None         # what the last answer left open; the loan that just refused a jewel
        self.greeted, self.say, self.log = set(), [], []  # greeted: each lender is on a call of its own
        self.now = self.rescue.next()
        self._start_here()

    def _start_here(self):
        self.past.clear()
        self.first = self._copy()

    def _copy(self):
        return copy.deepcopy({k: v for k, v in vars(self).items() if k not in ("past", "step", "first")})

    # ---- moves ------------------------------------------------------------
    @change("start", "pause", "lender", "done")
    def go(self, yes=True, text=None, typed=True):
        """Meena's yes: Midas asks its next question. Her "not now" ends the call with the plan as it is.
        With loans of their own, a person can also stop at any question and carry on from the plan later."""
        if self.phase in ("lender", "done") and (not self.own or yes == (self.phase == "lender")):
            raise NotNow("there is nothing to carry on with")
        self._note("meena", text, typed)
        self.now = action, loan, topic, _ = self._next()
        if not yes or action not in ("ask", "follow_up", "get_detail"):
            return self._finish()
        if action == "follow_up":
            self.rescue.asked_again(loan, topic)
        self._ask(loan, topic, again=action == "follow_up")

    @change("done")
    def ask(self, loan, topic):
        """The visitor picks something a lender still has to answer: the manager has decided, or the fee is known now."""
        left = ({k for k, a in self.rescue.said.items() if a in OPEN} | {row[:2] for row in self.rescue.not_heard()}
                | {(x["loan"], x["topic"]) for x in self.unsettled() if x["said"]})
        if not self.own or (loan, topic) not in left:
            raise NotNow("nobody is waiting for that answer")
        self.gave_up.discard((loan, topic))
        again = (loan, topic) in self.rescue.said
        if again:
            self.rescue.asked_again(loan, topic)
        self._ask(loan, topic, again=again)

    @change("lender", "readback")
    def lender_says(self, text, facts, typed, pressed=False):
        """pressed: a button or the number box, so there were no words to misunderstand."""
        self._note(self.loan, text, typed)
        if pressed and text:
            self.log[-1]["pressed"] = True
        reading = self.topic if self.phase == "readback" else None
        answers = [f for f in facts if f["topic"] in QUESTIONS]
        self.rescue.hear(self.loan, answers, text)
        for f in answers:
            key = self.loan, f["topic"]
            if self.rescue.said[key] == "yes" and self.conditions.get(key) is None:
                self.conditions.pop(key, None)  # nobody ever said what it was, and now there is none
            elif self.rescue.said[key] == f["answer"] == "yes_if":
                self.conditions[key] = ((f["condition"] if "condition" in f else f.get("quote") or text) or "")[:CONDITION] or None
        for f in facts:
            if f["topic"] in NUMBERS and f["answer"] not in OPEN | {"no"} and f["amount"] is not None and 0 <= f["amount"] <= MOST:
                self._hold(f["topic"], f["amount"], f.get("quote") or text, text)
        self.refused = self.loan if any((f["topic"], f["answer"]) == ("takes", "no") for f in answers) else self.refused
        heard = {f["topic"] for f in answers} | {w["topic"] for w in self.waiting if w["loan"] == self.loan}
        if reading:
            return self._onward()  # a new number is read back, and without one the same number is read again
        if self.topic in heard:
            if self.rescue.said.get((self.loan, self.topic)) in OPEN:
                self.open = self.loan, self.topic
            self._onward()
        elif self.topic in QUESTIONS:
            self.fallback = "buttons"
        elif self.own and not text:  # "They don't know"
            self._leave(self.topic)
        else:
            self._failed(self.topic)

    @change("start", "lender", "readback", "accept", "pause")
    def stuck(self, text, typed):
        """The words arrived but could not be understood: a person presses the answer instead."""
        self._note(self.loan if self.phase in ("lender", "readback") else "meena", text, typed)
        self.fallback = "type" if self.phase == "accept" and self.waiting[0]["amount"] is None else "buttons"

    @change("lender", "readback", "accept", "pause")
    def aside(self, kind, text, typed):
        """A reply that is not an answer. Midas answers it in one fixed line and asks the same thing again. No answer is written down."""
        key = self.phase, self.loan, self.topic, kind
        self.asides[key] = self.asides.get(key, 0) + 1
        asked = next(line for line in reversed(self.log) if line["who"] == "midas")
        self._note(self.loan if self.phase in ("lender", "readback") else "meena", text, typed)
        if self.own:  # nobody to talk back to: the visitor is telling Midas what a lender said
            if kind == "dont_know" and self.phase == "lender" and not any(c.isdigit() for c in text):  # "around 20000" is worth another go
                return self._leave(self.topic)
            self.fallback = "buttons"
            return None
        if self.phase in ("pause", "accept"):
            self._reassure(kind)
        elif kind == "dont_know":
            return self._failed(self.topic, "number")
        else:
            self.say = []
            self._lead(kind)
            self._speak(self.loan, asked["text"], asked["meaning"])
            if kind == "wait":
                self.say.pop()  # it stays on the page, but nobody who said "one minute" wants to hear it again at once
        if self.asides[key] > ASIDES:
            self.fallback = "buttons"

    @change("start", "lender", "readback", "accept", "pause")
    def silent(self):
        """A recording with no words in it. Ask once more, then offer typing, or the buttons where there is no text box."""
        twice, self.quiet = self.quiet == len(self.log), len(self.log)
        self.fallback = "again" if not twice else "buttons" if self.phase == "accept" else "type"

    @change("readback")
    def readback(self, ok, text=None, typed=True):
        self._note(self.loan, text, typed)
        item = self._reading()
        if not ok:
            return self._failed(item["topic"])
        item["read"] = True
        self._onward()

    @change("accept")
    def decide(self, fact_id, accept=False, amount=None, text=None, typed=True):
        """Meena accepts an amount, types the right one, or turns it down."""
        item = next((w for w in self.waiting if w["id"] == fact_id), None)
        if item is None or (accept and amount is None and item["amount"] is None):
            raise NotNow("there is no such amount to accept")
        self._note("meena", text, typed)
        self.loan, topic, typed_box = item["loan"], item["topic"], item["amount"] is None
        if amount is not None or accept:
            n = item["amount"] if amount is None else amount
            said = item["text"] if amount is None else ""  # a typed amount is not compared with the spoken words
            doubts = self.rescue.hear(self.loan, [{"topic": topic, "answer": "info", "amount": n}], said)
            if not doubts:
                self.waiting.remove(item)
                return self._onward()
            if typed_box or self.own:
                item["doubts"], self.fallback = doubts[0][1], "type"
                return None
        elif typed_box:  # leave it unknown; the page keeps saying that it is
            self.waiting.remove(item)
            self.gave_up.add((self.loan, topic))
            return self._onward()
        self._failed(topic)

    def paper(self, loan, what):
        """What a lender's paper must settle before this can be marked as confirmed. The sample family's papers are simulated, so
        only a condition has to be settled there. "due" and "deadline" are Midas's own names; the rest are the engine's."""
        topic, numbers, needed = PAPERS.get(what) or PAPERS["accept"]
        condition = next((c for c in self._open_conditions() if topic and (c["loan"], c["topic"]) == (loan, topic)), None)
        return {"numbers": [{"field": field, "topic": t, "needed": field in needed} for field, t in numbers.items()] if self.own else [],
                "jewel": what[7:] if self.own and what.startswith("accept ") else None,
                "condition": {"text": condition["text"]} if condition else None,
                "refusable": topic is not None and (self.own or condition is not None)}

    @change("done")
    def confirm_written(self, loan, what, amount=None, days=None, value=None, names_jewel=False, condition_met=False, refused=False):
        """A lender's paper. It counts only once it settles everything paper() asks for, and other terms than the plan's redo the plan."""
        wrote, r = {"amount": amount, "days": days, "value": value}, self.rescue
        if what == "more time":
            return self._more_time(loan, days)
        if self.now[:3] != ("get_written", loan, what):
            raise NotNow("that is not what is waiting to be written")
        asks, topic = self.paper(loan, what), (PAPERS.get(what) or PAPERS["accept"])[0]
        if refused and asks["refusable"]:
            r.hear(loan, [{"topic": topic, "answer": "no", "amount": None, "written": True}])
            if not self.own:
                return self._onward()
            self.now = self._next()
            return self._finish()
        if (refused or (asks["jewel"] and not names_jewel) or (asks["condition"] and not condition_met)
                or any(n["needed"] and wrote[n["field"]] is None for n in asks["numbers"])):
            raise NotNow("the paper does not settle this yet")
        self.quoted.pop(loan, None)
        before = r.best_plan(), self._conditions(), r.loans
        for n in asks["numbers"]:
            said = wrote[n["field"]]
            if n["topic"] == "due":
                if said != r.best_plan()["pay"][loan]:
                    self.quoted[loan] = said
                    return
            elif said is not None and n["topic"] == "value":
                self._revalue(what[7:], said)
            elif said is not None and r.hear(loan, [{"topic": n["topic"], "answer": "info", "amount": said, "written": True}]):
                self.quoted[loan] = said
                return
        p = r.best_plan()
        if (what, loan) in needs(p, r.loans):  # other terms may mean another plan, which has no use for this paper
            if what == "exact amount due":
                self.due[loan] = p["pay"][loan]
            r.written.add((what, loan))
        self.now = self._next()
        if self.own and (self.now[0] == "ready" or before != (p, self._conditions(), r.loans)):  # the plan reads differently now
            self._finish()

    def _more_time(self, loan, days):
        if not self.own or days is None or loan not in self.rescue.best_plan()["unfixed"]:
            raise NotNow("nobody is waiting for more time there")
        self.rescue.loans[loan] = dict(self.rescue.loans[loan], deadline=days)
        self.extended.add(loan)
        self.assumed.discard((loan, "deadline"))
        self.now = self._next()
        self._finish()

    def _revalue(self, name, value):
        """What the lender that takes this jewel says it is worth.
        ponytail: one value per jewel, so its old lender's sum uses it too. Keep one per lender if they ever differ in a plan."""
        for i, l in self.rescue.loans.items():
            if name in l["items"]:
                self.rescue.loans[i] = dict(l, items=l["items"] | {name: (value, l["items"][name][1])})
        self.priced.add(name)

    def what_if(self, loan, topic):
        """What the plan would be if this yes turned into a no. It is worked out on a copy, so nothing here changes."""
        if self.phase != "done" or (loan, topic) not in {(x["loan"], x["topic"]) for x in self.unsettled()}:
            raise NotNow("the plan does not count on that answer")
        twin = object.__new__(Call)
        twin.__dict__.update(self._copy(), past=deque(), step=self.step, loan=loan)
        twin.rescue.hear(loan, [{"topic": topic, "answer": "no", "amount": None}])
        twin.now = twin._next()
        return {"loan": loan, "topic": topic} | explain.difference(self, twin)

    def undo(self):
        if not self.past:
            raise NotNow("nothing to undo")
        self.__dict__.update(self.past.pop())
        self.step += 1

    def restart(self):
        self.past.clear()
        self.__dict__.update(copy.deepcopy(self.first))
        self.step += 1

    def household(self, loans, cash, own=False, ask_in="hi-IN", assumed=(), language="en-IN"):
        """A family's loans, or somebody's own. Editing loans of their own keeps every answer that still fits them."""
        if own and self.own and (self.rescue.said or self.rescue.known):
            kept, due, again = self._still_holds(loans)
            self.restore(loans, cash, ask_in, *kept, assumed, due, language)
            self.again = again
            self._start_here()
        else:
            self._begin(loans, cash, own, ask_in, assumed, language)
        self.step += 1

    def _still_holds(self, loans):
        """((answers, numbers, papers) that are still about these loans, the amounts on those papers, what to ask again).
        A lender's answers were about what is owed to it and the gold it holds. A yes to take gold was about the other loans' gold, and
        a yes to combine was about every loan. A new limit, deadline or cash sum changes no answer."""
        r, old, moved, free = self.rescue, self.rescue.loans, {}, list(loans)
        gold = {id(l): {(name.casefold(), value) for name, (value, _) in l["items"].items()} for l in [*old.values(), *loans.values()]}
        for i, l in old.items():
            same = [j for j in free if loans[j]["owed"] == l["owed"] and gold[id(loans[j])] == gold[id(l)]]
            if same:
                moved[i] = i if i in same else same[0]
                free.remove(moved[i])
        whole = len(moved) == len(old) == len(loans)

        def holds(i, topic):
            others = set().union(*(gold[id(l)] for k, l in old.items() if k != i))
            now = set().union(*(gold[id(l)] for k, l in loans.items() if k != moved.get(i)))
            return i in moved and (whole if topic in ("joins", "join_fee") else others <= now if topic in ("takes", "intake_days") else True)

        def paper_holds(what, i):
            if what.startswith("value "):
                return (what[6:].casefold(), old[i]["items"][what[6:]][0]) in gold[id(loans[moved[i]])] if i in moved else False
            if what == "more time":
                return i in moved and loans[moved[i]]["deadline"] == old[i]["deadline"]
            return holds(i, (PAPERS.get(what) or PAPERS["accept"])[0])

        keep = self._saved()
        answers = [(moved[x["loan"]], x["topic"], x["label"], x["condition"]) for x in keep["answers"] if holds(x["loan"], x["topic"])]
        numbers = [(moved[x["loan"]], x["topic"], x["amount"]) for x in keep["numbers"] if holds(x["loan"], x["topic"])]
        papers = [(x["what"], moved[x["loan"]]) for x in keep["written"] if paper_holds(x["what"], x["loan"])]
        again = [(moved.get(i, i), topic) for i, topic in [*r.said, *sorted(r.known)] if not holds(i, topic) and moved.get(i, i) in (loans if i in moved else free)]
        return (answers, numbers, papers), {moved[i]: n for i, n in self.due.items() if i in moved}, again

    def restore(self, loans, cash, ask_in, answers, numbers, written, assumed=(), due=None, language="en-IN"):
        """A plan of the visitor's own that their browser kept. The engine hears every answer again, so nothing in it is taken on trust."""
        self._begin(loans, cash, True, ask_in, assumed, language)
        for loan, topic, amount in numbers:
            self.rescue.hear(loan, [{"topic": topic, "answer": "info", "amount": amount}])
        for loan, topic, label, condition in answers:
            self.rescue.hear(loan, [{"topic": topic, "answer": label, "amount": None}])
            if label == "yes_if" or condition:
                self.conditions[loan, topic] = condition
        self.rescue.written |= set(written) & needs(self.rescue.best_plan(), self.rescue.loans)
        self.extended = {i for what, i in written if what == "more time"}
        self.priced = {what[6:] for what, i in written if what.startswith("value ") and what[6:] in self.rescue.loans[i]["items"]}
        pay = self.rescue.best_plan()["pay"] if due is None else due  # after an edit, a paper about another amount no longer counts
        self.due = {i: n for i, n in pay.items() if ("exact amount due", i) in self.rescue.written}
        self.now = self._next()
        if answers or numbers or self.rescue.written:
            self._finish()
        self._start_here()

    # ---- what happens next --------------------------------------------------
    def _next(self):
        """rescue.next(), but a number given up on is not asked for again."""
        pay = self.rescue.best_plan()["pay"]
        for loan in [i for i, n in self.due.items() if pay.get(i) != n]:  # that paper was about another plan
            self.rescue.written.discard(("exact amount due", loan))
            del self.due[loan]
        action, loan, topic, why = self.rescue.next()
        if self.own and action in ("ask", "get_detail", "follow_up") and (better := self._fewer_calls(action)):
            return better
        if action == "get_detail" and (loan, topic) in self.gave_up:
            left = [row for row in self.rescue.not_heard() if row[:2] not in self.gave_up]
            return ("get_detail", *left[0]) if left else ("unknown", loan, topic, why)
        return action, loan, topic, why

    def _fewer_calls(self, action):
        """The visitor rings every lender, so: only questions that can matter, and all of one lender's in one go. None: the planner's own choice."""
        r, here = self.rescue, self.loan
        for loan, topic, what in r.not_heard():
            agreed = topic not in COST_OF or r.said.get((loan, COST_OF[topic])) in YES  # a fee needs its yes first
            if loan == here and agreed and (loan, topic) not in self.gave_up:
                return "get_detail", loan, topic, what
        if action != "ask":
            return None
        short = {i for i, l in r.loans.items() if family_cover({i: l}) < 0}
        kept = {i: [must for _, must in l["items"].values()] for i, l in r.loans.items()}  # must-keep gold never travels
        useful = {"joins": lambda i: any(not any(kept[k]) for k in kept if k != i),
                  "takes": lambda i: i in short and any(not all(kept[k]) for k in kept if k != i),
                  "frees": lambda i: bool(short - {i}) and not all(kept[i])}
        _, hope, table = next_question(r.loans, r.cash, r.answers())
        table = [(key, no) for key, no in table if useful[key[1]](key[0])]
        table.sort(key=lambda row: row[0][0] != here)  # the worst "no" still comes first among one lender's questions
        return next((("ask", *key, (hope["cash"], no["cash"], no["unfixed"])) for key, no in table), None)

    def _onward(self):
        self.say = []
        if item := self._reading():
            self.phase, self.loan, self.topic = "readback", item["loan"], item["topic"]
            return self._speak(self.loan, *read_back(item["amount"]))
        if self.waiting:
            self.phase = "accept"
            self.fallback = "type" if self.waiting[0]["amount"] is None else None
            return None
        self.now = action, loan, topic, _ = self._next()
        if action in ("ask", "get_detail") and (self.own or not self.open):
            return self._ask(loan, topic)
        if action in ("ask", "get_detail", "follow_up") and not self.own:  # a manager's answer takes days, so nobody waits for it here
            self.phase = "pause"
            self._explain(loan)
            self.told = self.say[-1]["text"], self.say[-1]["meaning"]
            self.open = self.refused = None
            return None
        self._finish()

    def _ask(self, loan, topic, again=False, lead=None):
        self.phase, self.loan, self.topic, self.say, self.open, self.refused = "lender", loan, topic, [], None, None
        speaks = self.ask_in[loan]
        asks = OWN if self.own else {"hi-IN": ASK, "en-IN": ASK_ENGLISH}
        if loan not in self.greeted:
            self.greeted.add(loan)
            self._speak(loan, asks[speaks]["hello"], asks["en-IN"]["hello"], speaks)
        if lead:
            self._lead(lead)
        name = self._jewel(loan, topic)
        l = self.rescue.loans[loan]
        line, three, worth = "again" if again and topic == "frees" else topic, len(self.rescue.loans) == 3, l["items"].get(name)
        kind = jewel(name)

        def worded(code):
            # Hindi questions are in Roman letters, with English words for jewels and amounts
            every, money, words = ("teeno" if three else "saare", amount_words, "en-IN") if code == "hi-IN" else (ALL[code][three], rupees, code)
            thing = OBJECTS[words].get(kind, kind)
            return asks[code][line].format(all=every, jewel=thing, jewel_obj=thing, jewel_plain=PLAIN[words].get(kind, kind), value=money(worth[0]) if worth else "", owed=money(l["owed"]))
        self._speak(loan, worded(speaks), worded("en-IN"), speaks)
        if self.own and self.language not in (speaks, "en-IN"):  # what they are about to ask, in words they can read
            self.log[-1]["yours"] = worded(self.language)

    def _lead(self, kind):
        """One line to a lender before the question comes again."""
        loans, topic, values = self.rescue.loans, self.topic, {}
        line = "why_frees" if kind == "why" and topic in ("frees", "release_fee") else kind
        if kind == "details":
            name = self._jewel(self.loan, topic) if topic in ("takes", "frees", "release_fee") else None
            worth = next((l["items"][name][0] for l in loans.values() if name in l["items"]), None)
            line = "details_joins" if topic in ("joins", "join_fee") else "details_jewel" if worth else "details"
            owed = [l["owed"] for l in loans.values()] if line == "details_joins" else [loans[self.loan]["owed"]]
            values = {"jewel": jewel(name) if worth else "", "value": worth or 0, "owed": owed}
        said = [text[line].format(jewel=values.get("jewel", ""), value=money(values.get("value", 0)), owed=explain.listed(map(money, values.get("owed", [])), word))
                for text, money, word in zip((ASIDE, ASIDE_ENGLISH), (amount_words, rupees), ("aur", "and"), strict=True)]
        self._speak(self.loan, said[0][0].upper() + said[0][1:], said[1])
        self.log[-1]["aside"] = True

    def _reassure(self, kind):
        """The same to Meena: one line, then what she was asked. In the accept phase that is the number on the page."""
        self.say = []
        if kind == "money" and self.phase == "pause":
            self._tell("so_far", cash=rupees(self.rescue.best_plan()["cash"]), lender=self.now[1])
        elif kind in ("explain", "wait", "worry", "other") and (kind, self.phase) != ("explain", "accept"):
            self._tell(kind)
        english, tamil = self.names[self.waiting[0]["loan"] if self.waiting else self.loan]
        asked = self.told if self.phase == "pause" else (TAMIL["right_number"].format(lender=tamil), ENGLISH["right_number"].format(lender=english))
        self._speak("meena", *asked, "ta-IN")  # a line of its own, so its sound is already there

    def _failed(self, topic, lead="sorry"):
        """A number was wrong or missing. Ask once more, then let someone type it."""
        key = self.loan, topic
        if self.own and self.phase == "lender":
            self.fallback = "buttons"
            return None
        self.waiting = [w for w in self.waiting if (w["loan"], w["topic"]) != key]
        if self.own:
            return self._ask(self.loan, topic)
        self.tries[key] = self.tries.get(key, 0) + 1
        if self.tries[key] < TRIES:
            return self._ask(self.loan, topic, lead=lead)
        self.rescue.cannot_price(self.loan, topic)
        self._hold(topic, None, "", "")
        self._onward()

    def _leave(self, topic):
        """The lender does not know the number. The page keeps saying that it is missing."""
        self.gave_up.add((self.loan, topic))
        self._onward()

    def _finish(self):
        self.phase, self.say, self.open, self.refused = "done", [], None, None
        p, r = self.rescue.best_plan(), self.rescue
        out = {i for _, i, _ in p["moves"]} - set(p["close"]) - set(p.get("join", {"takes": ()})["takes"])
        freed = next(((name, i) for name, i, _ in p["moves"] if i in out and r.loans[i]["release_fee"]), None)
        unknown, waits = r.not_heard(), [i for (i, _), a in r.said.items() if a in OPEN]
        cash = rupees(p["cash"])
        if self.own and self.now[0] == "ask":  # the plan still counts on a yes nobody has given
            return self._tell("so_far", cash=cash, lender=self.now[1])
        if p["unfixed"]:
            covered = [n for i, l in r.loans.items() if i in p["pay"] or any(to == i for _, _, to in p["moves"])
                       for n, (_, must) in sorted(l["items"].items(), key=lambda kv: not kv[1][1])]
            self._tell("partly", cash=cash, jewel=jewel(covered[0])) if covered else self._tell("too_little")
        elif unknown:
            self._tell("so_far", cash=cash, lender=unknown[0][0])
        elif self.own and (hangs := self._open_conditions()):
            self._tell("so_far", cash=cash, lender=hangs[0]["loan"])
        elif r.status() == "ready_to_start":  # every paper is in, or the plan needs none
            self._tell("enough_written" if p["cash"] else "nothing_written", cash=cash)
        elif freed:
            fee = rupees(r.loans[freed[1]]["release_fee"])
            self._tell("new_plan", lender=freed[1], cash=cash, fee=fee, jewel=jewel(freed[0]))
        else:
            self._tell("enough" if p["cash"] else "nothing", cash=cash)
        if waits:
            self._tell("no_answer_yet", lender=waits[-1])

    def _explain(self, asking):
        """Tell Meena why the call is on hold."""
        if not self.open:
            if self.refused:
                self._tell("refused", lender=self.refused)
            return self._tell("still_open", lender=asking)
        loan, topic = self.open
        if self.rescue.said[self.open] == "unclear":
            self._tell("unclear", lender=loan)
        elif topic == "frees" and (loan, "payoff") in self.rescue.known:
            payoff = rupees(self.rescue.loans[loan]["payoff"])
            self._tell("must_check_payoff", lender=loan, payoff=payoff, jewel=jewel(self._jewel(loan, topic)))
        else:
            self._tell("must_check", lender=loan)

    # ---- small helpers -------------------------------------------------------
    def _hold(self, topic, amount, quote, text):
        l = self.rescue.loans[self.loan]
        if amount is not None and (self.loan, topic) in self.rescue.known and l[topic] == amount:
            return  # said again, nothing new
        self.waiting = [w for w in self.waiting if (w["loan"], w["topic"]) != (self.loan, topic)]
        self.count += 1
        doubts = self.rescue.doubts(self.loan, {"topic": topic, "amount": amount}, text)
        self.waiting.append({"id": f"f_{self.count}", "loan": self.loan, "topic": topic, "amount": amount, "quote": quote,
                             "doubts": doubts, "text": text, "read": self.own or topic not in RUPEES or amount is None})

    def _loans(self, ids):
        return f"the {' and '.join(self.names[i][0] for i in ids)} {'loan' if len(ids) == 1 else 'loans'}"

    def _reading(self):
        return next((w for w in self.waiting if not w["read"]), None)

    def _jewel(self, loan, topic):
        """The jewel the plan would move into this loan ("takes") or out of it, or else any that may travel."""
        into = topic == "takes"
        moves = [n for n, src, to in self.rescue.best_plan()["moves"] if loan == (to if into else src)]
        return next(iter(moves), None) or next((n for i, l in self.rescue.loans.items() if (i != loan) == into
                                                for n, (_, must) in l["items"].items() if not must), "jewel")

    def _note(self, who, text, typed=True):
        if text:
            self.log.append({"who": who, "text": text, "typed": typed})

    def _speak(self, to, text, meaning, language="hi-IN"):
        line = {"to": to, "language": language, "text": text, "meaning": meaning}
        self.say.append(line)
        self.log.append({"who": "midas", "typed": False} | line)

    def _tell(self, template, **values):
        english, theirs = self.names[values["lender"]] if "lender" in values else ("", "")
        kind = values.get("jewel", "jewel")
        text = TELL[self.language][template].format(**values | {"lender": theirs}, jewel_obj=OBJECTS[self.language].get(kind, kind),
                                                    jewel_plain=PLAIN[self.language].get(kind, kind))
        meaning = ENGLISH[template].format(**values | {"lender": english})
        if self.say and self.say[-1]["to"] == "meena":  # one breath, one sound file
            self.log.pop()
            before = self.say.pop()
            text, meaning = before["text"] + " " + text, before["meaning"] + " " + meaning
        self._speak("meena", text, meaning, self.language)

    # ---- the page ------------------------------------------------------------
    def view(self):
        r = self.rescue
        p, screen, (action, loan, topic, _) = r.best_plan(), r.screen(), self.now
        cover = {i: family_cover({i: l}) for i, l in r.loans.items()}
        return {
            "simulated": not self.own, "own": self.own, "language": self.language, "saved": self._saved() if self.own else None, "phase": self.phase, "step": self.step, "fallback": self.fallback, "can_undo": bool(self.past),
            "speaking_to": self.loan if self.phase in ("lender", "readback") else "meena",
            "asking": self.topic if self.phase in ("lender", "readback") else None,
            "heard": self._heard(),
            "opening": {"one_by_one": simple_topup(r.loans), "together": family_cover(r.loans)},
            "cash": r.cash,
            "loans": {i: {"name": self.names[i][0], "lender": self.names[i][1], "ask_in": self.ask_in[i], "owed": l["owed"], "payoff": l["payoff"], "limit": l["limit"], "deadline": l["deadline"],
                          "short": max(0, -cover[i]), "room": max(0, cover[i]), "firm": self._firm(p, i),
                          "items": [{"name": n, "value": v, "must_keep": must} for n, (v, must) in l["items"].items()]}
                      for i, l in r.loans.items()},
            "answers": [{"loan": i, "topic": t, "label": a} for (i, t), a in r.said.items()],
            "plan": screen | {"unfixed": list(p["unfixed"]), "moves": [list(m) for m in p["moves"]], "pay": p["pay"],
                              "close": list(p["close"]), "join": p.get("join")},
            "conditions": self._conditions(),
            "again": [{"loan": i, "topic": t} for i, t in self.again if (i, t) not in r.said and (i, t) not in r.known],
            "plus": [{"loan": i, "topic": t} for i, t, _ in r.not_heard()],
            "watch": self._watch(p),
            "trace": self._trace(p),
            "explain": explain.why_this(self, p) if self.phase == "done" else [],
            "yeses": self.unsettled() if self.phase == "done" else [],
            "next": {"action": action, "loan": loan, "topic": topic} | self._stakes(),
            "why": self._why(),
            "waiting": [{k: w[k] for k in ("id", "loan", "topic", "amount", "quote", "doubts")} for w in self.waiting],
            "status": r.status(), "say": list(self.say), "log": list(self.log)}

    def _yeses(self, p):
        """(the loan it helps, the yes it needs, the paper that settles it), for every yes this plan counts on."""
        join, out = p.get("join"), []
        if join:
            out += [(i, (join["to"], "joins"), ("written refinance offer", join["to"])) for i in (join["to"], *join["takes"])]
        for name, src, to in p["moves"]:
            if ("accept " + name, to) in needs(p, self.rescue.loans):  # gold that travels with a combined loan needs no yes of its own
                out += [(to, (to, "takes"), ("accept " + name, to))]
                out += [] if src in p["close"] else [(to, (src, "frees"), ("part-release terms", src))]
        return out

    def _conditions(self):
        """Each condition the plan rests on, and how far it is settled: "unknown" (nobody said what it is), "pending", "said" (a plain yes
        since) or "written". One that ended in a no is "refused": the plan no longer counts on it. jewels: what waits for it."""
        r, p, found = self.rescue, self.rescue.best_plan(), {}
        for _, key, paper in self._yeses(p):
            if key in self.conditions:
                state = "written" if paper in r.written else "said" if r.said[key] == "yes" else "pending" if self.conditions[key] else "unknown"
                found[key] = min(state, found.get(key, state), key=STATES.index)  # two jewels, two papers: the one further behind
        refused = {key: "refused" for key in self.conditions if r.said.get(key) == "no"}
        return [{"loan": i, "topic": t, "text": self.conditions[i, t], "state": state,
                 "jewels": [n for n, src, to in p["moves"] if state != "refused" and i == (src if t == "frees" else to)]}
                for (i, t), state in (found | refused).items()]

    def unsettled(self):
        """Each yes the plan counts on that is not in writing yet. Any of them can still turn into a no."""
        r = self.rescue
        keys = dict.fromkeys(key for _, key, paper in self._yeses(r.best_plan()) if paper not in r.written)
        return [{"loan": i, "topic": topic, "said": r.said.get((i, topic)) in YES} for i, topic in keys]

    def _open_conditions(self):
        return [c for c in self._conditions() if c["state"] in ("unknown", "pending")]

    def _firm(self, p, i):
        """How sure this loan's part of the plan is: "hoped" until every lender it rests on has said yes, "condition" while one of them set a
        condition, then "said", and "written" once all of it is on paper. None: the plan does nothing for this loan."""
        r, join, close = self.rescue, p.get("join"), p["close"]
        keys = [(key, paper) for x, key, paper in self._yeses(p) if x == i]
        yes, paper = [r.said.get(key) in YES for key, _ in keys], {x for _, x in keys}  # what must have been said, and what must be written
        if join and i in (join["to"], *join["takes"]):
            paper |= {("payoff quote", x) for x in join["takes"]}
        for src in {src for name, src, to in p["moves"] if to == i and src in close and ("accept " + name, to) in needs(p, r.loans)}:
            yes += [(src, "payoff") in r.known]
            paper |= {("release date", src)}
        if i in close:
            yes += [(i, "payoff") in r.known]
            paper |= {("payoff quote", i)}
        if i in p["pay"]:
            yes += [False]  # the sum is Midas's own until the lender writes it down
            paper |= {("exact amount due", i)}
        if not paper or i in p["unfixed"]:
            return None
        if paper <= r.written:
            return "written"
        hangs = any(r.said.get(key) == "yes_if" and x not in r.written for key, x in keys)
        return "hoped" if not all(yes) else "condition" if hangs else "said"

    def _saved(self):
        """Everything restore() needs, in the shape api/models.py checks."""
        r = self.rescue
        return {"cash": r.cash, "ask_in": next(iter(self.ask_in.values())), "language": self.language,
                "loans": [{"owed": l["owed"], "deadline": None if (i, "deadline") in self.assumed else l["deadline"],
                           "limit": None if (i, "limit") in self.assumed else l["limit"], "ask_in": self.ask_in[i],
                           "jewels": [{"name": n, "value": v, "must_keep": must} for n, (v, must) in l["items"].items()]}
                          for i, l in r.loans.items()],
                "answers": [{"loan": i, "topic": t, "label": a, "condition": self.conditions.get((i, t))} for (i, t), a in r.said.items()],
                "numbers": [{"loan": i, "topic": t, "amount": r.loans[i][t]} for i, t in sorted(r.known)],
                "written": [{"loan": i, "what": w} for w, i in sorted(r.written | {("more time", i) for i in self.extended}
                                                                         | {("value " + n, i) for i, l in r.loans.items() for n in l["items"] if n in self.priced})]}

    def _heard(self):
        """The words the last move came from, spoken or typed, and what Midas took from them. Undo takes back exactly that move."""
        if not self.past:
            return None
        before = self.past[-1]
        said = next((x for x in self.log[len(before["log"]):] if x["who"] != "midas" and not x.get("pressed")), None)
        if said is None:
            return None
        was, had = before["rescue"].said, {w["id"] for w in before["waiting"]}
        got = [{"topic": t, "label": a, "amount": None} for (i, t), a in self.rescue.said.items() if was.get((i, t)) != a]
        got += [{"topic": w["topic"], "label": None, "amount": w["amount"]} for w in self.waiting if w["id"] not in had and w["amount"] is not None]
        return {"who": said["who"], "text": said["text"], "typed": said["typed"], "understood": got} if got or not said["typed"] else None

    def _stakes(self):
        action, _, _, why = self.now
        if action == "ask":
            return {"if_yes": why[0], "if_no": why[1]}
        return {"if_yes": why[1], "if_no": why[0]} if action == "follow_up" else {}

    def _why(self):
        action, loan, topic, why = self.now
        number = (topic or "").replace("_", " ").replace("payoff", "closing amount")
        lender = f"the {self.names[loan][0]} lender" if loan else ""
        if action == "ask" and why[0] == why[1] and why[2] == self.rescue.best_plan()["unfixed"]:
            return "The plan may need this answer. Ask it now, and you only call them once."
        if action == "ask":
            if why[2]:
                return f"Asking {lender} because a no would leave {self._loans(why[2])} short."
            return f"Asking {lender} because a no would raise the cash needed from {rupees(why[0])} to {rupees(why[1])}."
        if action == "follow_up":
            also = [i for i in self.rescue.best_plan()["unfixed"] if i not in why[2]]
            if why[1] < why[0]:
                return (f"Asking {lender} again because a yes would cut the cash needed from {rupees(why[0])} to {rupees(why[1])}, "
                        "before any new fee" + (f", and cover {self._loans(also)} too." if also else "."))
            return f"Asking {lender} again because a yes would cover {self._loans(also)} too, for {rupees(why[1])} before any new fee."
        if action == "get_detail":
            return f"Asking {lender} for the {number}, because the plan depends on it."
        if action == "unknown":
            return f"{lender.capitalize()} has not given the {number}, so this plan is not complete."
        if action == "get_written":
            what = f"that it will take the extra {explain.plain(topic[7:])}" if topic.startswith("accept ") else IN_WRITING[topic]
            met = ", and that its condition is met" if self.paper(loan, topic)["condition"] else ""
            return f"Next: ask {lender} to confirm in writing {what}{met}."
        return "Every yes this plan needs is in writing."

    def _trace(self, p):
        """How the cash was worked out: the engine's own steps, where each figure came from, and what nobody has confirmed."""
        r, out = self.rescue, steps(self.rescue.hoped(), p)
        unknown = {(i, topic) for i, topic, _ in r.not_heard()}
        for row in out["loans"]:
            row["limit_assumed"] = (row["loan"], "limit") in self.assumed
            for j in row["items"]:
                j["from"] = "lender" if j["name"] in self.priced else "entered"
        for part in out["parts"]:
            topic = {"close": "payoff"}.get(part["kind"], part["kind"])
            part["known"] = (part["loan"], topic) not in unknown
        used = sorted(self.assumed) + sorted(key for key in unknown if key[1] in ("payoff", "release_days"))
        used += [(i, "intake_days") for i in sorted({to for _, _, to in p["moves"]}) if (i, "intake_days") not in r.known]
        return out | {"assumed": [{"loan": i, "topic": topic, "value": r.loans[i][topic]} for i, topic in used]}

    def _watch(self, p):
        """The lowest value the receiving lender may put on the gold before the plan breaks."""
        if not p["moves"]:
            return None
        to, join, loans = p["moves"][0][2], p.get("join"), self.rescue.loans
        l, paid, lender = loans[to], p["pay"].get(to, 0), f"The {self.names[to][0]} lender"
        if join and join["to"] == to:
            least = lowest_value(join["new_loan"], 0, min(l["limit"], band(join["new_loan"])), paid)
            return f"{lender} must value all the gold at {rupees(least)} or more"
        gone = {n for n, src, _ in p["moves"] if src == to}
        stay = {n: v for n, v in l["items"].items() if n not in gone}
        held = family_cover({to: {"owed": 0, "limit": 100, "items": stay}})  # the engine adds up the gold that stays
        names = [explain.plain(n) for n, _, t in p["moves"] if t == to]
        return (f"{lender} must value the {names[0] if len(names) == 1 else 'extra jewels'} at "
                f"{rupees(lowest_value(l['owed'], held, l['limit'], paid))} or more")


IN_WRITING = {"payoff quote": "the amount to close the loan", "exact amount due": "the exact amount due",
              "written refinance offer": "the offer to combine the loans", "release date": "the date it returns the jewel",
              "part-release terms": "the terms for freeing one jewel"}


def rehearse(call, lines):
    """Play lender lines, with everyone else saying yes, up to the next question or the end."""
    lines = list(lines)
    while True:
        if call.phase == "readback":
            call.readback(True, "Haan")
        elif call.phase == "accept":
            call.decide(call.waiting[0]["id"], accept=True)
        elif call.phase == "pause":
            call.go(text="சரி")
        elif call.phase == "lender" and lines:
            line = lines.pop(0)
            call.lender_says(line["say"], line["facts"], typed=True)
        else:
            return
