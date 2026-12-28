"""What Sarvam adds: three ways of reading the same made-up lender replies, scored on saved answers. Free, no key needed.

Run: uv run python -X utf8 scripts/score.py [--misses]

rules   keyword rules anyone could write in an afternoon, below. Written once, on 28 December 2026, before their score was
        seen, and not changed since. They knew the style of the lines, so they are not a weak opponent on purpose.
105B    Sarvam 105B's own answer, taken as it comes.
Midas   105B, then our checks in plain code, then Prism (sarvam/understand.py).

The authors wrote and labelled every line. These are not recordings of real lenders."""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from engine.planner import QUESTIONS
from engine.session import COST_OF, NUMBERS
from sarvam.client import Sarvam
from sarvam.understand import PROMPT, SCHEMA, _json, _numbers, understand, words

SETS = {"lender": "guided the work", "heard": "guided the work", "fresh": "guided the work", "blind": "blind on its first run",
        "check_first": "written to study one mistake"}
YES, NOT_YES = {"yes", "yes_if"}, {"no", "needs_approval", "unclear"}

# ---- the keyword rules ----
NO = "no not nahi nahin can't don't cannot never band mana नहीं ना बंद मना इल्ल இல்ல இல்லை மாட்டோம் முடியாது"
ASK = "manager approval permission check checking dekhna dekhenge poochna maybe may regional head boss मैनेजर manager से शायद देखना पूछना மேனேஜர் கேட்டு சொல்றோம் சொல்ல பார்க்கணும்"
IF = "if but lekin agar after baad pehle first लेकिन अगर बाद पहले पर ஆனா இருந்தா பண்ணிட்டு முதல்ல"
AGREE = ("yes sure haan han okay ok can lenge jayega jayegi sakta sakte aaiye हाँ हां जी ठीक जाएगा सकता सकते लेंगे आइए ஆமா சரி முடியும் விடலாம் எடுத்துக்கலாம் "
         "எடுத்துக்குவோம் விடுவோம்")
NO, ASK, IF, AGREE = (set(words(x)) for x in (NO, ASK, IF, AGREE))
DAY = re.compile(r"day|din|दिन|நாள்", re.IGNORECASE)
FEE_OF = {yes: fee for fee, yes in COST_OF.items()}
FREE = re.compile(r"\bno fee|\bfree\b|koi fee nahi|same day", re.IGNORECASE)


def rules(question, say):
    """A refusal word means no, then "ask or check", then a condition, then a yes. Numbers go to days or to the fee by the word near them."""
    said, facts = set(words(say)), []
    if question in QUESTIONS:
        answer = "no" if said & NO else "needs_approval" if said & ASK else "yes_if" if said & AGREE and said & IF else "yes" if said & AGREE else "unclear"
        facts.append((question, answer, -1))
    money = question if question in NUMBERS and "days" not in question else FEE_OF.get(question, "payoff")
    days = question if question in NUMBERS and "days" in question else "intake_days" if question == "takes" else "release_days"
    for n in _numbers(say):
        facts.append((days if n < 60 and DAY.search(say) else money, "info", n))
    if question in NUMBERS and FREE.search(say):
        facts.append((question, "info", 0))
    return dedupe(facts), True


def dedupe(facts):
    return list({f[0]: f for f in facts}.values())


def alone(client, question, say):
    """105B's reply as it comes: no check of the quotes, no second reading, no Prism. A fee it wrote on the yes itself still counts."""
    reply = client.chat([{"role": "system", "content": PROMPT}, {"role": "user", "content": _json(question=question, transcript=say)}], SCHEMA, max_tokens=800)
    facts = []
    for f in reply["facts"]:
        fee = f["topic"] in FEE_OF and f["amount"] >= 0
        facts += [(FEE_OF[f["topic"]], "info", f["amount"])] if fee else []
        facts.append((f["topic"], f["answer"], -1 if fee else f["amount"]))
    return dedupe(facts), True


def midas(client, question, say):
    found, agreed = understand(client, question, say)
    return [(f["topic"], f["answer"], -1 if f["amount"] is None else f["amount"]) for f in found], agreed


def language(say):
    if re.search(r"[\u0B80-\u0BFF]", say):
        return "Tamil"
    if re.search(r"[\u0900-\u097F]", say):
        return "Hindi"
    roman = set(words("haan nahi hai hoga hogi honge ke ka ki mein se le lenge do din teen saat sau rupaye hazaar karenge aap madam na baad aaiye jayega lagenge padega dijiye mil lagte agar"))
    return "Hindi in Roman letters" if set(words(say)) & (roman - {"do", "madam", "se"}) else "English"


def mark(want, got, agreed, tally):
    """Adds one reply to the tally. Only what is applied counts: a reading that Midas blocks changes nothing."""
    truth = {t: (a, n) for t, a, n in want}
    used = {t: (a, n) for t, a, n in got if t in QUESTIONS or t in NUMBERS} if agreed else {}
    pushy = not agreed and {a for a, _ in truth.values()} == {"unclear"}  # "pay first" is right only when it is stopped
    tally["replies"] += 1
    right = pushy or used == {t: v for t, v in truth.items() if t in QUESTIONS or t in NUMBERS}
    tally["right"] += right
    tally["wrong yes"] += any(a in YES and truth.get(t, ("unclear", 0))[0] in NOT_YES for t, (a, _) in used.items())
    tally["buttons opened"] += not agreed
    for t, (a, n) in truth.items():
        if a == "info":
            tally["amounts"] += 1
            tally["amounts right"] += used.get(t) == (a, n)
        for kind, of in (("yes_if", "conditions"), ("no", "refusals"), ("needs_approval", "must ask")):
            if a == kind:
                tally[of] += 1
                tally[of + " right"] += used.get(t, ("",))[0] == a
        if a == "yes_if" and used.get(t, ("",))[0] == "yes":
            tally["conditions lost"] += 1
    tally["amounts wrong"] += sum(a == "info" and n >= 0 and truth.get(t) != (a, n) for t, (a, n) in used.items())
    return right


def score(client=None):
    """{reader: {group: tally}}, where a group is "all", a set of lines or a language. Also every miss, for docs/evaluation.md."""
    client = client or Sarvam(ROOT / "recordings", mode="replay")
    readers = {"rules": lambda q, s: rules(q, s), "105B": lambda q, s: alone(client, q, s), "Midas": lambda q, s: midas(client, q, s)}
    out, misses = {r: {} for r in readers}, []
    for name in SETS:
        for row in json.loads((ROOT / f"data/{name}_lines.json").read_text(encoding="utf-8")):
            want = [tuple(f) for f in row["facts"]]
            for reader, read in readers.items():
                got, agreed = read(row["question"], row["say"])
                for i, group in enumerate(("all", name, language(row["say"]))):
                    right = mark(want, got, agreed, out[reader].setdefault(group, Counter()))
                    if not i and not right:
                        misses.append((reader, name, row["id"], row["say"], want, got, agreed))
    return out, misses


def casual(client=None):
    """Of the casual replies that hold no yes ("who gave you my number"), how many each reader would take as one."""
    client = client or Sarvam(ROOT / "recordings", mode="replay")
    rows = json.loads((ROOT / "data/casual_lines.json").read_text(encoding="utf-8"))
    rows = [x for x in rows["guide"] + rows["blind"] if x["to"] == "lender" and x["asked"] in QUESTIONS and not YES & set(x["want"])]
    readers = {"rules": lambda q, s: rules(q, s), "105B": lambda q, s: alone(client, q, s), "Midas": lambda q, s: midas(client, q, s)}
    out = {}
    for reader, read in readers.items():
        taken = []
        for x in rows:
            got, agreed = read(x["asked"], x["say"])
            if agreed and any(t in QUESTIONS and a in YES for t, a, _ in got):
                taken.append(x["say"])
        out[reader] = taken
    return len(rows), out


def speeds(book=ROOT / "recordings/ledger.jsonl"):
    """Median and slowest 5% in milliseconds for each kind of call, from the local ledger. It is not in the repo."""
    kinds = {}
    for line in book.read_text(encoding="utf-8").splitlines() if book.exists() else ():
        row = json.loads(line)
        if not row.get("failed") and "ms" in row:
            kinds.setdefault(row["kind"], []).append(row["ms"])
    return {k: (len(v), sorted(v)[len(v) // 2], sorted(v)[int(len(v) * 0.95)]) for k, v in kinds.items()}


def report(out):
    """The three tables, as docs/evaluation.md prints them. tests/test_evaluation.py checks that they still match."""
    of = lambda t, k: f"{t[k + ' right']} of {t[k]}"
    lines = ["| Reader | Exactly right | Amounts exact | Wrong or invented amounts | Conditions heard | Conditions taken as a plain yes | Refusals heard | \"I must ask\" heard | Wrong yes used | Buttons opened instead |", "| --- " * 10 + "|"]
    for reader, groups in out.items():
        t = groups["all"]
        lines.append(f"| {reader} | {t['right']} of {t['replies']} | {of(t, 'amounts')} | {t['amounts wrong']} | {of(t, 'conditions')} | {t['conditions lost']} | "
              f"{of(t, 'refusals')} | {of(t, 'must ask')} | {t['wrong yes']} | {t['buttons opened']} |")
    for title, groups in (("Set", list(SETS)), ("Language", sorted(set(out["Midas"]) - {"all", *SETS}))):
        lines += ["", f"| {title} | Replies | " + " | ".join(f"{r}: right, wrong yes" for r in out) + " |", "| --- " * (2 + len(out)) + "|"]
        for g in groups:
            lines.append(f"| {g}{' (' + SETS[g] + ')' if g in SETS else ''} | {out['Midas'][g]['replies']} | " + " | ".join(f"{out[r][g]['right']}, {out[r][g]['wrong yes']}" for r in out) + " |")
    return lines


def main():
    out, misses = score()
    print("\n".join(report(out)))
    n, taken = casual()
    print(f"\nOf {n} casual replies with no yes in them, taken as a yes: " + ", ".join(f"{r} {len(x)}" for r, x in taken.items()))
    for r, x in taken.items():
        if x:
            print(f"  {r}: {x}")
    if speeds():
        print("\n| Call | Times | Median ms | Slowest 5% ms |\n| --- | --- | --- | --- |")
        for k, (n, mid, slow) in speeds().items():
            print(f"| {k} | {n} | {mid} | {slow} |")
    if "--misses" in sys.argv:
        for m in misses:
            print(*m, sep=" | ")


if __name__ == "__main__":
    main()
