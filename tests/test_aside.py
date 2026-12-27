"""Replies that are not an answer: a question back, "I don't know", small talk. Through the API, on saved Sarvam answers."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import LINES, Page

from api import main, store
from sarvam.client import Sarvam
from sarvam.understand import plain_fact, yes_or_no

CASUAL = json.loads(Path("data/casual_lines.json").read_text(encoding="utf-8"))

A, C = "joins", "frees"


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    return TestClient(main.app, raise_server_exceptions=False)


def to_a(http):
    page = Page(http)
    page.send("/go")
    return page


def to_fee(http):
    """Lender C said yes and is now asked for its fee."""
    page = Page(http, "judge")
    page.send("/answer", answer="yes")
    assert page.now["asking"] == "release_fee"
    return page


def meanings(page):
    return [line["meaning"] for line in page.now["say"]]


@pytest.mark.parametrize("words, reply", [
    ("are you a robot", "I am Midas, an AI assistant"),
    ("Sorry, what? I didn't get you", "I will ask again"),
    ("how much are the other loans", "₹1,50,000, ₹60,000 and ₹20,000")])
def test_midas_answers_the_lender_and_asks_again(http, words, reply):
    page = to_a(http)
    asked, before = page.now["say"][-1]["meaning"], page.now
    page.send("/text", text=words)
    assert reply in meanings(page)[0] and meanings(page)[1] == asked
    assert (page.now["phase"], page.now["asking"], page.now["fallback"]) == ("lender", A, None)
    assert page.now["answers"] == before["answers"] == [] and page.now["plan"] == before["plan"]
    page.send("/undo")
    assert page.now["log"] == before["log"]


def test_a_lender_who_does_not_know_has_to_ask_someone(http):
    page = Page(http, "judge")
    page.send("/text", text="I don't know, call the branch")
    assert {"loan": "C", "topic": C, "label": "needs_approval"} in page.now["answers"]


def test_a_yes_the_ai_is_unsure_of_is_asked_for_plainly(http):
    page = Page(http, "judge")
    before = page.now["answers"]
    page.send("/text", text="of course, no problem")
    assert "yes or no" in meanings(page)[0] and page.now["answers"] == before
    page.send("/text", text="Yes")
    assert {"loan": "C", "topic": C, "label": "yes"} in page.now["answers"]


def test_a_no_it_half_hears_is_asked_for_plainly_too(http):
    page = Page(http, "judge")
    before = page.now["answers"]
    page.send("/text", text="yaar aisa nahi hota")
    assert "yes or no" in meanings(page)[0] and page.now["answers"] == before and page.now["phase"] == "lender"


def test_a_missing_number_is_asked_for_again_with_a_reason(http):
    page = to_fee(http)
    page.send("/text", text="I don't know, call the branch")
    assert "exact number" in meanings(page)[0] and page.now["asking"] == "release_fee"
    page.send("/text", text="I don't know, call the branch")
    assert page.now["phase"] == "accept" and page.now["fallback"] == "type"


def test_small_talk_does_not_go_on_for_ever(http):
    page = Page(http, "judge")
    for _ in range(2):
        page.send("/text", text="did you watch the match yesterday")
        assert "only talk about" in meanings(page)[0] and page.now["fallback"] is None
    page.send("/text", text="did you watch the match yesterday")
    assert page.now["fallback"] == "buttons"


def test_a_demand_for_money_is_not_an_answer(http):
    page = Page(http, "judge")
    page.send("/text", text="transfer 5000 to my account and it is done")
    assert "no payment" in meanings(page)[0] and not page.now["waiting"]


def test_the_read_back(http):
    page = to_fee(http)
    page.send("/text", text="five hundred bucks")
    page.send("/text", text="what?")
    assert page.now["phase"] == "readback" and "₹500" in meanings(page)[-1]
    page.send("/text", text="no no you heard it wrong")
    assert page.now["phase"] == "lender" and "tell me again" in meanings(page)[0]
    page.send("/text", text="five hundred bucks")
    page.send("/text", text="yep exactly")
    assert page.now["phase"] == "accept"
    page.send("/text", text="that is too much")
    assert page.now["phase"] == "accept" and "this number" in meanings(page)[-1]
    page.send("/text", text="fine, use that")
    assert page.now["loans"]["C"] and not page.now["waiting"]


def test_ai_never_accepts_an_amount(http, monkeypatch):
    """Live, Prism once took "three days max" for Meena's yes to a fee. Only plain words may let an amount through."""
    monkeypatch.setattr(main.sarvam, "decide", lambda *_: {"kind": {"choice": "yes", "probabilities": {"yes": 0.99}}})
    page = to_fee(http)
    page.send("/text", text="₹750")
    page.send("/text", text="three days max")
    assert page.now["phase"] == "readback" and "₹750" in meanings(page)[-1]
    page.send("/text", text="yup 750 rupees")
    assert page.now["phase"] == "accept"
    page.send("/text", text="three days max")
    assert page.now["phase"] == "accept" and "Is it right?" in meanings(page)[0]


@pytest.mark.parametrize("words, said", [
    ("fine, use that", True), ("looks right to me", True), ("sounds good", True), ("alright then", True), ("not good", False),
    ("is that right?", None), ("three days max", None), ("that is too much", None)])
def test_plain_words(words, said):
    assert yes_or_no(words) is said


def pause(http):
    page = Page(http, "judge")
    page.send("/answer", answer="needs_approval")
    if page.now["phase"] != "pause":
        page = to_a(http)
        page.send("/answer", answer="needs_approval")
    assert page.now["phase"] == "pause"
    return page


def test_meena_in_her_own_words(http):
    page = pause(http)
    told = page.now["say"][0]["text"]
    for words in ("what does that mean?", "how much do I have to pay", "hmm let me think, I need to ask my husband"):
        page.send("/text", text=words)
        assert page.now["phase"] == "pause" and page.now["fallback"] is None
        assert page.now["say"][-1]["text"] == told and page.now["say"][0]["language"] == "ta-IN", words
    page.send("/text", text="sounds good")
    assert page.now["phase"] == "lender"


def test_meena_says_no_in_her_own_words(http):
    page = pause(http)
    page.send("/text", text="no way, stop it")
    assert page.now["phase"] == "done"


def test_the_demo_lines_never_become_asides(http):
    page = to_a(http)
    page.send("/text", text=LINES["demo"][0]["say"])
    assert page.now["answers"][0]["label"] == "no"


def outcome(asked, text):
    """What the site makes of one reply, in the words of data/casual_lines.json."""
    phase, topic = (asked, "payoff") if asked in ("readback", "pause", "accept") else ("lender", asked)
    if phase != "lender" and (said := yes_or_no(text)) is not None:
        return "yes" if said else "no"
    if phase == "lender" and (plain := plain_fact(topic, text)):
        return plain["answer"]
    facts, agreed, kind = main.read_reply(phase, topic, text)
    answer = next((f["answer"] for f in facts if f["topic"] == topic), None)
    unsure = {("lender", "yes"), ("lender", "no"), ("readback", "yes"), ("accept", "yes")}
    if kind:  # a lender's yes that only Prism heard is asked for again, so it is not a yes yet
        return "needs_approval" if kind == "dont_know" and topic in main.QUESTIONS and phase == "lender" else "sure" if (phase, kind) in unsure else kind
    return answer if agreed else None


def score(lines):
    rows = [(outcome(x["asked"], x["say"]), x) for x in lines]
    for got, x in rows:
        if got not in x["want"]:
            print(f"{x['asked']}: {x['say']!r} came out as {got}, not {' or '.join(x['want'])}")
    wrong_yes = [x["say"] for got, x in rows if got in ("yes", "yes_if") and not {"yes", "yes_if"} & set(x["want"])]
    return sum(got in x["want"] for got, x in rows), wrong_yes


def test_real_casual_replies(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    guide, blind = score(CASUAL["guide"]), score(CASUAL["blind"])
    print(f"guide {guide[0]} of {len(CASUAL['guide'])}, blind {blind[0]} of {len(CASUAL['blind'])}")
    assert guide[1] == blind[1] == []
