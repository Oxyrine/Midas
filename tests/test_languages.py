"""Ten languages: each lender is asked in its own, and the visitor is told in theirs. Wording files, then the API on saved answers."""
import json
import re
from pathlib import Path
from string import Formatter
from types import SimpleNamespace as N

import pytest
from test_own import OWN, SAYS, ask_around, edit, http, mine  # noqa: F401 - http is a fixture

from api import main, store
from sarvam.client import Sarvam
from sarvam.letter import LANGUAGES
from sarvam.understand import PROMPT, _numbers, plain_fact, prompt, yes_or_no
from sarvam.wording import ENGLISH, OWN_ENGLISH
from scripts.ten_languages import questions

FILES = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in Path("data/languages").glob("*.json")}
SCREEN = FILES["en-IN"]["screen"]
TOLD = ["so_far", "partly", "too_little", "enough", "nothing", "enough_written", "nothing_written", "new_plan", "no_answer_yet"]
ASKED = ["joins", "takes", "frees", "again", "payoff", "release_fee", "join_fee", "release_days", "hello"]
NEW = [c for c in LANGUAGES if c not in ("ta-IN", "hi-IN")]


def slots(line):
    return {name.split("_")[0] for _, name, _, _ in Formatter().parse(line) if name}  # jewel_obj and jewel_plain are both a jewel


def lines(code):
    return {(part, key): line for part in ("ask", "tell", "screen") for key, line in FILES[code].get(part, {}).items()}


def test_every_language_has_every_line():
    assert FILES.keys() == {*LANGUAGES, "en-IN"}
    for code in LANGUAGES:
        file = FILES[code]
        assert list(file["screen"]) == list(SCREEN), code
        assert code == "ta-IN" or list(file["tell"]) == TOLD, code  # the approved Tamil stays in wording.py
        assert code in ("ta-IN", "hi-IN") or list(file["ask"]) == ASKED, code
        if code != "ta-IN":
            assert len(file["names"]["all"]) == 2 and len(file["names"]["places"]) == 3
            assert list(file["names"]["jewels"]) == ["bangle", "necklace", "chain", "ring", "earring", "jewel"]


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_line_keeps_its_blanks_and_its_own_letters(code):
    english = {"ask": OWN_ENGLISH, "tell": ENGLISH, "screen": SCREEN}
    for (part, key), line in lines(code).items():
        assert slots(line) == slots(english[part][key]), (code, key)
        words = re.sub(r"\{\w+\}|\bAI\b", "", line)
        assert LANGUAGES[code][2].search(words) and not re.search(r"[A-Za-z]", words), (code, key)
        assert ("?" in line) == ("?" in english[part][key]), (code, key)


def test_each_lender_is_asked_in_its_own_language_and_the_visitor_is_told_in_theirs(http):  # noqa: F811
    loans = [loan | {"ask_in": code} for loan, code in zip(OWN["loans"], ("te-IN", "en-IN", "ta-IN"), strict=True)]
    page = mine(http, loans=loans, language="te-IN")
    page.send("/go")
    heard = {}
    while page.now["phase"] != "done":
        if page.now["phase"] == "accept":
            page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
            continue
        loan, topic = page.now["speaking_to"], page.now["asking"]
        for line in page.now["say"]:
            heard.setdefault(loan, set()).add(line["language"])
            assert line["meaning"] and "{" not in line["text"]
        if (loan, topic) == ("A", "joins"):
            assert page.now["say"][-1]["text"] == "మా మూడు గోల్డ్ లోన్లను కలిపి ఒకే లోన్‌గా మార్చగలరా?"
        reply = SAYS.get((loan, topic))
        page.send("/answer", **({"answer": reply or "no"} if topic in ("joins", "takes", "frees") else {"amount": reply} if reply else {}))
    assert heard == {"A": {"te-IN"}, "B": {"en-IN"}, "C": {"ta-IN"}}
    last = page.now["say"][-1]
    assert last["language"] == "te-IN" and "గాజు లోన్ ఇచ్చినవాళ్లు ఇంకా జవాబు చెప్పలేదు." in last["text"]
    assert "The bangle lender has not answered yet." in last["meaning"]
    assert page.now["language"] == "te-IN" and page.now["loans"]["C"]["lender"] == "గాజు" and page.now["loans"]["C"]["ask_in"] == "ta-IN"


def test_a_question_in_a_language_the_visitor_may_not_read_comes_in_theirs_too(http):  # noqa: F811
    def asked(mine_, lender):
        page = mine(http, loans=[loan | {"ask_in": lender} for loan in OWN["loans"]], language=mine_)
        page.send("/go")
        return page.now["log"][-1]
    telugu = asked("te-IN", "te-IN")["text"]
    assert asked("te-IN", "kn-IN")["yours"] == telugu != asked("te-IN", "kn-IN")["text"]
    for same in (("te-IN", "te-IN"), ("en-IN", "kn-IN")):  # they can read it already: it is theirs, or the English is under it
        assert "yours" not in asked(*same)


def test_a_plan_kept_before_the_visitor_had_a_language_still_opens(http):  # noqa: F811
    page = mine(http, ask_in="ta-IN")
    page.send("/go")
    ask_around(page, SAYS)
    old = json.loads(json.dumps(page.now["saved"]))
    del old["language"]
    for loan in old["loans"]:
        del loan["ask_in"]
    back = http.post("/api/sessions", json={"saved": old}).json()
    assert back["language"] == "en-IN" and {x["ask_in"] for x in back["loans"].values()} == {"ta-IN"}
    assert back["plan"] == page.now["plan"] and back["say"][-1]["text"] == back["say"][-1]["meaning"]


def test_a_language_goes_with_its_loan(http):  # noqa: F811
    loans = [loan | {"ask_in": code} for loan, code in zip(OWN["loans"], ("ta-IN", "hi-IN", "te-IN"), strict=True)]
    page = mine(http, loans=loans, language="te-IN")
    page.send("/go")
    ask_around(page, SAYS)
    answers = page.now["answers"]
    edit(page, lambda loans: loans[1].update(ask_in="te-IN"), language="en-IN")  # a language changes no answer
    assert page.now["answers"] == answers and page.now["again"] == [] and page.now["loans"]["B"]["ask_in"] == "te-IN"
    assert page.now["say"][-1]["language"] == page.now["language"] == "en-IN"
    edit(page, lambda loans: loans.pop(0), language="te-IN")  # C moves up to B
    assert [x["ask_in"] for x in page.now["loans"].values()] == ["te-IN", "te-IN"]
    assert http.post("/api/sessions", json={"saved": page.now["saved"]}).json()["saved"] == page.now["saved"]


def test_the_sample_family_keeps_its_two_languages(http):  # noqa: F811
    page = mine(http, own=False, language="te-IN", loans=[loan | {"ask_in": "te-IN"} for loan in OWN["loans"]])
    page.send("/go")
    assert {line["language"] for line in page.now["say"]} == {"hi-IN"} and page.now["language"] == "ta-IN"


@pytest.mark.parametrize("mine_, lender, guess, again", [
    ("te-IN", "kn-IN", "te-IN", None), ("te-IN", "kn-IN", "kn-IN", None), ("te-IN", "kn-IN", "hi-IN", None),
    ("te-IN", "kn-IN", "ml-IN", "te-IN"), ("en-IN", "kn-IN", "te-IN", "kn-IN")])
def test_an_answer_may_come_in_either_language(monkeypatch, tmp_path, mine_, lender, guess, again):
    """Sarvam guesses what each clip is in. A guess that is neither person's language, Hindi nor English is heard once more."""
    sent = []

    def transcribe(language_code=None, **_):
        sent.append(language_code)
        return N(transcript="nahi" if guess == "hi-IN" or language_code else "లేదు", language_code=language_code or guess)
    from fastapi.testclient import TestClient
    from test_voice import clip, speak
    monkeypatch.setattr(main, "sarvam", Sarvam(tmp_path, "live", 5, N(speech_to_text=N(transcribe=transcribe))))
    monkeypatch.setattr(main, "sessions", store.Store())
    web = TestClient(main.app, raise_server_exceptions=False)
    page = mine(web, language=mine_, loans=[loan | {"ask_in": lender} for loan in OWN["loans"]])
    page.http = web
    page.send("/go")
    speak(page, clip("x"))
    assert sent == ([None, again] if again else [None])
    assert page.now["answers"] == [{"loan": "A", "topic": "joins", "label": "no"}]


PLAIN = {  # (yes, no, "in three days") the way people say them
    "te-IN": ("అవును", "లేదండి", "మూడు రోజుల్లో"), "kn-IN": ("ಹೌದು", "ಇಲ್ಲ", "ಮೂರು ದಿನಗಳಲ್ಲಿ"), "ml-IN": ("അതെ", "ഇല്ല", "മൂന്ന് ദിവസത്തിൽ"),
    "mr-IN": ("हो", "नाही", "तीन दिवसांत"), "bn-IN": ("হ্যাঁ", "না", "তিন দিনে"), "gu-IN": ("હા", "ના", "ત્રણ દિવસમાં"),
    "pa-IN": ("ਹਾਂ ਜੀ", "ਨਹੀਂ", "ਤਿੰਨ ਦਿਨਾਂ ਵਿੱਚ"), "od-IN": ("ହଁ", "ନା", "ତିନି ଦିନରେ")}


@pytest.mark.parametrize("code", PLAIN)
def test_a_plain_yes_or_no_costs_nothing_in_any_language(code):
    yes, no, days = PLAIN[code]
    assert yes_or_no(yes) is True and yes_or_no(no) is False
    assert plain_fact("frees", yes)["answer"] == "yes" and plain_fact("frees", f"{no}.")["answer"] == "no"
    assert plain_fact("frees", yes + "?") is None and yes_or_no(f"{yes} {days}") is None
    assert list(_numbers(days)) == [3]


def test_the_prompt_changes_only_for_a_new_language():
    """The saved answers depend on every word of it."""
    assert prompt() == prompt(("en-IN", "ta-IN", "hi-IN")) == PROMPT
    assert prompt(("te-IN", "hi-IN", "kn-IN")).startswith(
        "You turn one spoken turn from a gold loan lender into facts. The speaker may mix Telugu, Kannada, Hindi and English.")
    assert prompt(("te-IN",)).split("\n", 1)[1] == PROMPT.split("\n", 1)[1]


@pytest.mark.parametrize("code", FILES)
def test_the_sound_bought_beforehand_is_of_the_words_a_call_says(http, code):  # noqa: F811
    bought = {(code, line) for code, _, line in questions()}
    page = mine(http, loans=[loan | {"ask_in": code} for loan in OWN["loans"]], language="en-IN")
    page.send("/go")
    said = {(line["language"], line["text"]) for line in page.now["say"]}
    assert len(bought) == 11 * 15 and said and said <= bought
    assert all(http.get(line["audio"]).status_code == 200 for line in page.now["say"])
