import json
import random
import re
import time
from pathlib import Path

import pytest

from api.call import Call, Desk, NotNow, rehearse
from engine.planner import QUESTIONS, household, loan
from engine.session import Rescue, fact
from sarvam.wording import ASK

LINES = json.loads(Path("data/lines.json").read_text(encoding="utf-8"))


def say(call, *facts, text="..."):
    call.lender_says(text, [{"quote": text, **f} for f in facts], typed=True)


def judge(n):
    call = Call("judge")
    rehearse(call, LINES["judge"][n:n + 1])
    return call.view()


def plan(call):
    return call.view()["plan"]


def same(a, b):
    return {k: v for k, v in a.items() if k != "step"} == {k: v for k, v in b.items() if k != "step"}


def test_demo_cash():
    call = Call("meena")
    v = call.view()
    assert v["opening"] == {"one_by_one": 31_500, "together": -500} and v["plan"]["cash_now"] == 500
    assert (v["phase"], v["next"]["action"], v["next"]["loan"], v["next"]["topic"]) == ("start", "ask", "A", "joins")
    assert {i: (x["short"], x["room"]) for i, x in v["loans"].items()} == {"A": (22_500, 0), "B": (9_000, 0), "C": (0, 31_000)}
    call.go()
    asked, cash, plus = [], [], []
    for line in LINES["demo"]:
        asked.append((call.loan, call.topic))
        rehearse(call, [line])
        cash.append(plan(call)["cash_now"])
        plus.append([(p["loan"], p["topic"]) for p in call.view()["plus"]])
    assert asked == [("A", "joins"), ("A", "takes"), ("C", "frees"), ("B", "takes"), ("C", "frees")]
    assert cash == [9_000, 9_000, 20_400, 20_400, 9_499]
    assert ("C", "release_fee") in plus[0] and ("C", "release_fee") in plus[1] and plus[4] == []
    v = call.view()
    assert v["phase"] == "done" and v["status"] == "estimate" and v["next"]["action"] == "get_written"
    assert v["say"][0]["text"] == "வளையல் கடன் கொடுத்தவங்க ஒரு வளையலைத் திருப்பித் தர ஒத்துக்கிட்டாங்க. அதுக்குக் கட்டணம் ₹499. கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, எல்லாம் சேர்த்து இப்போ ₹9,499 கட்டினா போதும்."


def test_where_the_demo_stops_for_a_person():
    call = Call("meena")
    call.go()
    for line in LINES["demo"][:2]:
        call.lender_says(line["say"], line["facts"], typed=False)
    call.lender_says(LINES["demo"][2]["say"], LINES["demo"][2]["facts"], typed=False)
    v = call.view()
    assert (v["phase"], v["speaking_to"]) == ("readback", "C")
    assert v["say"][0]["text"] == "Twenty thousand four hundred. Two, zero, four, zero, zero. Sahi hai?"
    call.readback(True)
    v = call.view()
    assert (v["phase"], v["speaking_to"], [w["topic"] for w in v["waiting"]]) == ("accept", "meena", ["payoff", "release_days"])
    call.decide(v["waiting"][0]["id"], accept=True)
    assert call.phase == "accept"
    call.decide(v["waiting"][1]["id"], accept=True)
    v = call.view()
    assert v["loans"]["C"]["payoff"] == 20_400
    assert v["phase"] == "pause" and v["say"][0]["language"] == "ta-IN" and "₹20,400" in v["say"][0]["text"]
    call.go()
    assert (call.phase, call.loan, call.topic) == ("lender", "B", "takes")
    call.lender_says(LINES["demo"][3]["say"], LINES["demo"][3]["facts"], typed=False)
    v = call.view()
    assert v["phase"] == "pause" and v["plan"]["unfixed"] == ["B"] and v["plan"]["cash_to_fix_all"] == 29_400
    assert v["say"][0]["text"].startswith("செயின் கடன் கொடுத்தவங்க கூடுதல் நகை வாங்க மாட்டேன்னு சொல்லிட்டாங்க.")
    call.go()
    assert call.view()["say"][0]["text"] == ("Kya is scheme mein part-release allowed hai? Ek bangle thirty thousand ka hai, "
                                             "aur loan twenty thousand ka.")


def test_judge_answers():
    v = judge(0)
    assert v["plan"]["cash_now"] == 10_999 and "₹1,999" in v["say"][0]["text"] and v["phase"] == "done"
    v = judge(1)
    assert v["plan"]["cash_now"] == 20_400 and v["phase"] == "done" and v["status"] == "partly_fixed"
    v = judge(2)
    assert v["plan"]["cash_now"] == 20_400 and v["phase"] == "done" and v["status"] == "waiting_for_manager"


def test_unaccepted_amount_changes_nothing():
    call = Call("judge")
    say(call, fact("frees", "yes"))
    assert (call.phase, call.topic) == ("lender", "release_fee")  # a yes without its fee: ask for the fee
    before = plan(call)
    say(call, fact("release_fee", amount=499), text="four ninety-nine")
    assert plan(call) == before and call.view()["waiting"][0]["amount"] == 499
    call.readback(True)
    assert plan(call) == before
    call.decide(call.view()["waiting"][0]["id"], accept=True)
    assert plan(call)["cash_now"] == 9_499


def test_fee_never_accepted():
    call = Call("judge")
    say(call, fact("frees", "yes"), fact("release_fee", amount=490), text="Haan, fee four ninety-nine")
    call.readback(False)
    assert (call.phase, call.topic, call.view()["waiting"]) == ("lender", "release_fee", [])
    say(call, fact("release_fee", amount=490), text="four ninety-nine")
    call.readback(True)
    card = call.view()["waiting"][0]
    assert card["doubts"] == ["the words and the number do not match"]
    call.decide(card["id"], accept=True)  # accepted, but the words say 499
    v = call.view()
    assert v["fallback"] == "type" and v["plan"]["cash_now"] == 20_400 and v["waiting"][0]["amount"] is None
    with pytest.raises(NotNow):
        call.decide(v["waiting"][0]["id"], accept=True)  # there is no amount to accept
    call.decide(v["waiting"][0]["id"], amount=499)
    assert plan(call)["cash_now"] == 9_499 and call.phase == "done"


def test_number_nobody_can_give():
    call = Call("judge")
    say(call, fact("frees", "yes"))
    say(call)
    assert (call.phase, call.topic) == ("lender", "release_fee")
    say(call)
    v = call.view()
    assert v["fallback"] == "type" and v["phase"] == "accept"
    call.decide(v["waiting"][0]["id"])  # leave it
    v = call.view()
    assert v["phase"] == "done" and v["plan"]["cash_now"] == 20_400 and v["status"] == "waiting_for_manager"


def test_every_call_ends():
    """A lender who agrees to everything and never knows a number."""
    call = Call("meena")
    call.go()
    for _ in range(60):
        if call.phase == "lender":
            say(call, *([fact(call.topic, "yes")] if call.topic in ("joins", "takes", "frees") else []))
        elif call.phase == "accept":
            call.decide(call.view()["waiting"][0]["id"])
        elif call.phase == "pause":
            call.go()
    assert call.phase == "done" and call.view()["plus"]


def test_no_answer_opens_the_buttons():
    call = Call("judge")
    before = plan(call)
    say(call, text="hello?")
    v = call.view()
    assert v["fallback"] == "buttons" and v["phase"] == "lender" and v["say"] and plan(call) == before
    say(call, fact("release_fee", amount=1_999), text="fee 1999")  # the yes was missed, the fee was not
    assert call.view()["fallback"] == "buttons"
    say(call, fact("frees", "yes"), text="Yes")
    assert (call.phase, call.view()["waiting"][0]["amount"], call.view()["fallback"]) == ("readback", 1_999, None)
    call = Call("judge")
    call.stuck("???", typed=True)
    assert call.view()["fallback"] == "buttons" and plan(call) == before


def test_answers_that_must_not_count():
    call = Call("judge")
    say(call, fact("frees", "no"))
    with pytest.raises(NotNow):
        say(call, fact("frees", "yes"))  # the call is over
    call.undo()
    say(call, fact("frees", "no"), fact("payoff", "needs_approval", 21_000), text="21000 shayad")
    assert call.view()["waiting"] == []  # "perhaps 21,000" is not an amount
    call = Call("judge")
    say(call, fact("frees", "yes"), fact("release_fee", amount=-5), fact("release_days", amount=10**12))
    assert call.view()["waiting"] == []


def test_new_number_during_the_read_back():
    call = Call("judge")
    say(call, fact("frees", "yes"), fact("release_fee", amount=490), text="fee 490")
    say(call, fact("release_fee", amount=499), text="nahi, 499")
    v = call.view()
    assert v["phase"] == "readback" and [w["amount"] for w in v["waiting"]] == [499]
    say(call, text="kya?")
    assert call.phase == "readback" and call.view()["say"] == v["say"]  # said again


def test_no_fee_is_read_back_as_words():
    call = Call("judge")
    say(call, fact("frees", "yes"), fact("release_fee", amount=0), text="koi fee nahi")
    assert call.view()["say"][0]["text"] == "Koi fee nahi. Sahi hai?"


def test_watch():
    call = Call("judge")
    assert call.view()["watch"] == "The necklace lender must value the bangle at ₹26,471 or more"
    assert Call("meena").view()["watch"] == "The necklace lender must value all the gold at ₹2,70,000 or more"


def test_why():
    call = Call("meena")
    call.go()
    rehearse(call, LINES["demo"][:2])
    assert call.view()["why"] == "Asking the bangle lender because a no would raise the cash needed from ₹9,000 to ₹20,000."
    assert Call("judge").view()["why"] == ("Asking the bangle lender again because a yes would cut the cash needed from ₹20,400 to ₹9,000, "
                                           "before any new fee, and cover the chain loan too.")


def test_undo_and_restart():
    call = Call("judge")
    first = call.view()
    assert not first["can_undo"]
    say(call, fact("frees", "yes"), fact("release_fee", amount=499), text="fee 499")
    second = call.view()
    call.readback(True)
    call.undo()
    assert same(call.view(), second) and call.step > second["step"]
    call.undo()
    assert same(call.view(), first)
    with pytest.raises(NotNow):
        call.undo()
    say(call, fact("frees", "no"))
    call.restart()
    assert same(call.view(), first)


def test_refused_move_changes_nothing():
    call = Call("judge")
    before = call.view()
    for move in (call.go, lambda: call.readback(True), lambda: call.decide("f_1", accept=True), lambda: call.confirm_written("A", "x")):
        with pytest.raises(NotNow):
            move()
    assert call.view() == before


def test_meena_may_say_not_now():
    call = Call("meena")
    call.go()
    rehearse(call, LINES["demo"][:3])  # up to the question for B
    call.lender_says("Nahi", LINES["demo"][3]["facts"], typed=True)
    assert call.phase == "pause"
    call.go(yes=False)
    assert call.phase == "done" and call.view()["status"] == "waiting_for_manager"


def test_written_yeses_reach_ready():
    call = Call("judge")
    rehearse(call, LINES["demo"][4:])
    with pytest.raises(NotNow):
        call.confirm_written("A", "part-release terms")
    asked, whys = [], []
    while (n := call.view()["next"])["action"] == "get_written":
        assert call.view()["status"] == "estimate"
        whys.append(call.view()["why"])
        call.confirm_written(n["loan"], n["topic"], condition_met=n["loan"] == "A")
        asked.append((n["loan"], n["topic"]))
    assert ("C", "part-release terms") in asked and len(asked) == 3
    assert whys == ["Next: ask the necklace lender to confirm in writing that it will take the extra bangle, and that its condition is met.",
                    "Next: ask the chain lender to confirm in writing the exact amount due.",
                    "Next: ask the bangle lender to confirm in writing the terms for freeing one jewel."]
    assert call.view()["status"] == "ready_to_start"


def test_a_lender_is_never_asked_to_take_its_own_jewel():
    call = Call("meena")
    call._ask("B", "takes")
    assert "bangle" in call.view()["say"][-1]["text"]
    call._ask("C", "takes")
    assert "chain" in call.view()["say"][-1]["text"]
    call._ask("B", "frees")
    assert "chain" in call.view()["say"][-1]["text"]


@pytest.mark.parametrize("seed", range(6))
def test_random_moves_on_random_families(seed):
    """Whatever people say or click: no crash, no amount used before it is accepted, and a no stays a no."""
    rng = random.Random(seed)
    for _ in range(5):
        call = Call("meena")
        call.household(household(rng.choice(["random", "stretched"]), rng), rng.randrange(0, 60_000, 500))
        for _ in range(25):
            before, known, said = call.view(), dict(call.rescue.loans), dict(call.rescue.said)
            move = rng.choice(["talk", "talk", "yes", "yes", "undo", "stuck", "silent", "written"])
            try:
                if move == "talk":
                    topics = rng.sample(["joins", "takes", "frees", "payoff", "release_fee", "join_fee", "release_days", "other"], 2)
                    say(call, *[fact(t, rng.choice(["yes", "yes_if", "no", "unclear", "needs_approval"]) if t in QUESTIONS else "info",
                                     None if t in QUESTIONS else rng.choice([None, 0, 3, 499, 20_000, 10**9])) for t in topics])
                elif move == "yes" and call.phase == "readback":
                    call.readback(rng.random() < 0.8)
                elif move == "yes" and call.phase == "accept":
                    call.decide(call.waiting[0]["id"], **rng.choice([{"accept": True}, {}, {"amount": rng.choice([0, 499, 10**7])}]))
                elif move == "yes":
                    call.go()
                elif move == "undo":
                    call.undo()
                elif move == "stuck":
                    call.stuck("?", typed=False)
                elif move == "silent":
                    call.silent()
                else:
                    call.confirm_written(call.now[1], call.now[2])
            except NotNow:
                assert call.view() == before
                continue
            v = call.view()
            json.dumps(v)
            assert v["step"] == before["step"] + 1
            if move in ("talk", "stuck", "silent", "written"):
                assert call.rescue.loans == known  # no amount moves without Meena
                assert all(call.rescue.said[k] == "no" for k, a in said.items() if a == "no")
            assert not any("{" in line["text"] for line in v["say"])
            for lender in re.findall(r"Lender (\w) agreed", " ".join(line["meaning"] for line in v["say"])):
                assert call.rescue.said[lender, "frees"] in ("yes", "yes_if")  # Meena never hears of a yes nobody gave
            assert v["phase"] != "accept" or v["waiting"]


def test_desk_plans_like_the_engine():
    rng = random.Random(3)
    for _ in range(20):
        loans, cash = household("random", rng), rng.randrange(0, 90_000, 1_000)
        slow, quick = Rescue(loans, cash), Desk(loans, cash)
        for q in rng.sample([(i, t) for i in "ABC" for t in QUESTIONS], 4):
            f = fact(q[1], rng.choice(["yes", "no", "unclear"]))
            slow.hear(q[0], [f]), quick.hear(q[0], [f])
            assert (slow.screen(), slow.best_plan(), slow.next(), slow.status()) == (
                quick.screen(), quick.best_plan(), quick.next(), quick.status())


def test_nine_jewels_in_under_a_second():
    call = Call("meena")
    start = time.perf_counter()
    call.household({i: loan(80_000, {f"{i}{k}": (30_000 + k * 1_000, False) for k in range(3)}) for i in "ABC"}, 50_000)
    call.view()
    assert time.perf_counter() - start < 1


def test_other_families():
    call = Call("meena")
    call.household({"A": loan(100_000, {"ring": (100_000, False)}), "B": loan(10_000, {"ring": (90_000, False)})}, 5_000)
    v = call.view()
    assert [j["name"] for x in v["loans"].values() for j in x["items"]] == ["ring", "ring (B)"]
    assert v["opening"]["one_by_one"] == 15_000 and v["cash"] == 5_000 and v["phase"] == "start"
    call.go()
    assert call.view()["say"][-1]["text"] == "Kya aap uske saare gold loans ek loan mein combine kar sakte hain?"
    call.household({"A": loan(10_000, {"ring": (100_000, True)})}, 0)  # nothing is wrong with this one
    call.go()
    assert call.phase == "done" and call.view()["plan"]["cash_now"] == 0


def test_each_lender_is_greeted_once_on_its_own_call():
    call = Call("meena")
    call.go()
    rehearse(call, LINES["demo"])
    said = [(line["to"], line["text"]) for line in call.view()["log"] if line["who"] == "midas" and line["to"] != "meena"]
    assert [to for to, text in said if text == ASK["hello"]] == ["A", "C", "B"]
    for to in "ABC":
        assert next(text for who, text in said if who == to) == ASK["hello"]
    assert "?" not in ASK["hello"]  # so "haan, boliye" cannot be heard as a yes to it


def test_undo_and_starting_over_forget_the_greeting():
    call = Call("meena")
    call.go()
    first = call.view()["say"]
    assert first[0]["text"] == ASK["hello"]
    call.undo()
    call.go()
    assert call.view()["say"] == first
    call.restart()
    call.go()
    assert call.view()["say"] == first
    say(call, fact("joins", "no"))
    assert [line["text"] for line in call.view()["say"]] != first and ASK["hello"] not in [x["text"] for x in call.view()["say"]]


def test_playing_the_lender_does_not_greet_twice():
    call = Call("judge")  # C was greeted in the part already played
    assert [line["text"] for line in call.view()["log"] if line.get("to") == "C"].count(ASK["hello"]) == 1
    assert ASK["hello"] not in [line["text"] for line in call.view()["say"]]


def test_meaning_is_shown_under_everything_midas_says():
    call = Call("judge")
    rehearse(call, LINES["demo"][4:])
    v = call.view()
    assert v["say"][-1]["meaning"] == v["log"][-1]["meaning"] == "The bangle lender agreed to give back one bangle. The fee for that is ₹499. If the lenders confirm it in writing, ₹9,499 in total is enough now."
    assert all(bool(line.get("meaning")) == (line["who"] == "midas") for line in v["log"])
    heard = [line["meaning"] for line in v["log"] if line.get("to") == "C"]
    assert "Is part-release allowed in this scheme? One bangle is worth ₹30,000, and the loan is ₹20,000." in heard
    assert "₹20,400. Is that right?" in heard and "₹499. Is that right?" in heard
    call = Call("judge")
    say(call, fact("frees", "needs_approval"))  # two lines in one breath
    assert call.view()["say"][-1]["meaning"].endswith("on the rest. The bangle lender has not answered yet.")


def test_the_tamil_lines_aakash_approved():
    """Word for word. Changing one means asking him again, and buying its sound again."""
    demo, refusal = Call(), judge(1)
    heard = []
    demo.go()
    for line in [*LINES["demo"], None]:
        rehearse(demo, [line] if line else [])
        heard += [x["text"] for x in demo.log if x["who"] == "midas" and x["to"] == "meena"]
    assert list(dict.fromkeys(heard)) == [
        ("வளையல் கடன் கொடுத்தவங்ககிட்ட பேசினேன். முழு கடனையும் முடிக்க ₹20,400 கட்டணும்னு சொல்றாங்க. "
        "ஒரு வளையலை மட்டும் திருப்பித் தர, மேனேஜர்கிட்ட கேட்கணுமாம். கேட்கச் சொல்லட்டுமா?"),
        ("செயின் கடன் கொடுத்தவங்க கூடுதல் நகை வாங்க மாட்டேன்னு சொல்லிட்டாங்க. "
        "வளையல் கடன் கொடுத்தவங்களோட மேனேஜர் என்ன சொன்னார்னு இன்னும் தெரியல. திரும்பக் கேட்கட்டுமா?"),
        "வளையல் கடன் கொடுத்தவங்க ஒரு வளையலைத் திருப்பித் தர ஒத்துக்கிட்டாங்க. அதுக்குக் கட்டணம் ₹499. கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, எல்லாம் சேர்த்து இப்போ ₹9,499 கட்டினா போதும்."]
    assert refusal["say"][-1]["text"] == (
        "எல்லா கடனையும் இப்போ சரி பண்ண முடியாது. கடன் கொடுத்தவங்க எழுத்துல உறுதி பண்ணினா, ₹20,400 கட்டினா நெக்லஸைக் காப்பாத்தலாம். "
        "மத்த கடனுக்கு இன்னும் கொஞ்சம் நேரம் கேட்கலாம்.")
