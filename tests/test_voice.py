"""Speaking to Midas, through the API. Sarvam's speech service is a stand-in; every other answer is a saved one."""
import json
import shutil
import time
from types import SimpleNamespace as N

import pytest
from fastapi.testclient import TestClient
from test_api import LINES, Page

from api import main, store
from sarvam.client import Sarvam
from sarvam.intake import from_voice
from scripts.first_calls import MEENA
from scripts.warm_audio import ending, every_line

WEBM, MP4 = b"\x1aE\xdf\xa3", b"\0\0\0\x20ftypM4A "


def clip(text, head=WEBM, size=8_000):
    """A clip that "says" text: the stand-in reads it back out."""
    return (head + b"|" + text.encode() + b"|").ljust(size, b"\0")


@pytest.fixture(scope="session")
def answers(tmp_path_factory):
    folder = tmp_path_factory.mktemp("voice") / "recordings"
    return shutil.copytree("recordings", folder, ignore=shutil.ignore_patterns("voices", "ledger.jsonl"))


@pytest.fixture
def ears(monkeypatch, answers):
    """The site with speech working. ears.heard lists what Sarvam was sent."""
    heard = []

    def transcribe(file, **more):
        heard.append((file, more))
        return N(transcript=file[1].split(b"|")[1].decode(), language_code="hi-IN")
    (answers / "ledger.jsonl").unlink(missing_ok=True)
    for old in answers.glob("stt-*"):
        old.unlink()
    monkeypatch.setattr(main, "sarvam", Sarvam(answers, "record", 5, N(speech_to_text=N(transcribe=transcribe))))
    monkeypatch.setattr(main, "sessions", store.Store())
    return N(heard=heard, http=TestClient(main.app, raise_server_exceptions=False), spent=main.sarvam.spent)


def speak(page, audio, ok=200, mime="audio/webm;codecs=opus", turn=None, **query):
    page.n += 1
    query = {"turn_id": turn or f"turn-{page.n:04}", "step": page.now["step"]} | query
    r = page.http.post(page.url + "/turn", params=query, content=audio, headers={"Content-Type": mime})
    assert r.status_code == ok, r.text
    if ok == 200:
        page.now = r.json()
    return r.json()


def finish(page, lender_lines, say):
    """Play the demo to its end, with say(text) for every turn anyone takes."""
    lines, seen = list(lender_lines), []
    while page.now["phase"] != "done":
        phase = page.now["phase"]
        if phase == "lender" and not lines:
            break
        say(lines.pop(0) if phase == "lender" else "हाँ" if phase == "readback" else "சரி")
        seen.append({k: v for k, v in page.now.items() if k not in ("id", "log", "credits_left", "heard")}
                    | {"log": [{k: v for k, v in line.items() if k != "typed"} for line in page.now["log"]]})
    return seen


def said(page):
    """The words the page repeats, without what Midas took from them."""
    return page.now["heard"] and {k: page.now["heard"][k] for k in ("who", "text")}


def test_no_word_is_suggested_to_sarvam(ears):
    """Given a list of words to listen for, Saaras wrote "part-release" where a visitor had said something else."""
    speak(Page(ears.http, "judge"), clip("हाँ, कर सकते हैं।"))
    assert ears.heard and "keyterms" not in ears.heard[0][1]


def test_speaking_is_the_same_as_typing(ears):
    lines = [x["say"] for x in LINES["demo"]]
    typed, spoken = Page(ears.http), Page(ears.http)
    typed.send("/go"), spoken.send("/go")
    one = finish(typed, lines, lambda t: typed.send("/text", text=t))
    two = finish(spoken, lines, lambda t: speak(spoken, clip(t)))
    assert one == two and spoken.now["phase"] == "done" and spoken.now["plan"]["cash_now"] == 9_499
    assert {x["typed"] for x in spoken.now["log"] if x["who"] in "ABC"} == {False}


def test_what_sarvam_is_sent(ears):
    page = Page(ears.http, "judge")
    speak(page, clip("Haan"))
    speak(page, clip("हाँ, ok", MP4), mime="audio/mp4")
    assert [(f[0], f[2]) for f, _ in ears.heard] == [("clip.webm", "audio/webm"), ("clip.m4a", "audio/mp4")]


@pytest.mark.parametrize("audio, mime, status", [
    (clip("Haan"), "audio/wav", 415), (clip("Haan"), "text/html", 415), (clip("Haan"), "", 415),
    (clip("Haan", b"<html>"), "audio/webm", 415), (clip("Haan", MP4), "audio/webm", 415),
    (clip("Haan", size=300), "audio/webm", 400), (b"", "audio/webm", 400), (clip("Haan", size=2_500_000), "audio/webm", 413)])
def test_bad_clips_cost_nothing(ears, audio, mime, status):
    page = Page(ears.http, "judge")
    speak(page, audio, status, mime)
    assert ears.heard == [] and ears.spent() == 0 and ears.http.get(page.url).json() == page.now


def test_the_server_works_out_the_cost(ears):
    page = Page(ears.http, "judge")
    for i, size in enumerate((1_000, 20_000, 400_000), 1):  # a small file can still be a long recording
        speak(page, clip(f"hello {i}", size=size), seconds=0.3)  # and the browser has no say in it
        assert ears.spent() == pytest.approx(i * 29 / 60 * 0.49, abs=1e-3)


def test_same_clip_sent_twice(ears):
    page = Page(ears.http, "judge")
    first, spent = speak(page, clip("Yes, but the fee is ₹1,999."), turn="turn-same"), ears.spent()
    assert speak(page, clip("Yes, but the fee is ₹1,999."), turn="turn-same", step=0) == first
    assert len(ears.heard) == 1 and ears.spent() == spent
    speak(page, clip("Haan"), 409, step=0)  # an old page: nothing is heard, so nothing is paid
    assert len(ears.heard) == 1


@pytest.mark.parametrize("guess, asked", [("ur-IN", [None, "hi-IN"]), ("mr-IN", [None, "hi-IN"]), ("hi-IN", [None]), ("ta-IN", [None]), ("en-IN", [None])])
def test_a_language_midas_does_not_speak_is_heard_again(ears, guess, asked):
    """Sarvam guesses the language of each clip. A wrong guess turned a visitor's Hindi into words of another language."""
    sent = []

    def transcribe(language_code=None, **_):
        sent.append(language_code)
        wrong = guess in ("ur-IN", "mr-IN") and not language_code
        return N(transcript="کچھ اور" if wrong else "नहीं", language_code=language_code or guess)
    main.sarvam.sdk.speech_to_text.transcribe = transcribe
    page = Page(ears.http, "judge")
    speak(page, clip("x"))
    assert sent == asked
    assert page.now["heard"]["text"] == "नहीं" and page.now["phase"] == "done"


def test_a_second_hearing_that_fails_opens_the_buttons(ears):
    def transcribe(language_code=None, **_):
        if language_code:
            raise TimeoutError
        return N(transcript="کچھ اور", language_code="ur-IN")
    main.sarvam.sdk.speech_to_text.transcribe = transcribe
    page = Page(ears.http, "judge")
    speak(page, clip("x"))
    assert page.now["fallback"] == "buttons" and page.now["phase"] == "lender"


def test_clips_run_out(ears, monkeypatch):
    monkeypatch.setattr(store, "CLIPS", 3)
    page = Page(ears.http, "judge")
    page.send("/answer", answer="yes", amount=499)
    assert page.now["voice"] == "ready"
    for i in range(3):
        speak(page, clip(f"hello {i}"))
    assert page.now["voice"] == "used_up" and page.now["phase"] == "readback"
    speak(page, clip("Haan"), 409)
    assert len(ears.heard) == 3
    page.send("/text", text="Haan")
    assert page.now["phase"] == "accept"


def test_speech_down(ears, monkeypatch, caplog):
    def broken(**_):
        raise TimeoutError("key 1234 rejected")
    main.sarvam.sdk.speech_to_text.transcribe = broken
    page = Page(ears.http, "judge")
    plan = page.now["plan"]
    speak(page, clip("Haan"))
    assert page.now["fallback"] == "buttons" and page.now["plan"] == plan and page.now["phase"] == "lender"
    assert "TimeoutError" in caplog.text and "1234" not in caplog.text


def test_nothing_is_heard_after_the_end(ears):
    page = Page(ears.http, "judge")
    page.send("/answer", answer="no")
    assert page.now["phase"] == "done"
    speak(page, clip("Haan"), 409)
    assert ears.heard == []


def test_page_offers_voice_only_when_it_can_work(ears, monkeypatch, tmp_path):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)
    sdk = N()
    for client, voice in ((Sarvam(tmp_path, "live", 5, sdk), "ready"), (Sarvam(tmp_path, "live", 5), "off"),
                          (Sarvam(tmp_path, "replay", 5, sdk), "off"), (Sarvam(tmp_path, "live", 0, sdk), "off")):
        monkeypatch.setattr(main, "sarvam", client)
        assert Page(ears.http).now["voice"] == voice


def same_plan(page, before):
    return {k: v for k, v in page.now.items() if k not in ("step", "credits_left")} == {k: v for k, v in before.items() if k not in ("step", "credits_left")}


def test_not_what_they_said(ears):
    """The words just heard are on the page, and taking them back leaves everything as it was."""
    page = Page(ears.http, "judge")
    before = page.now
    assert before["heard"] is None
    speak(page, clip("Yes, but the fee is ₹1,999."))
    assert said(page) == {"who": "C", "text": "Yes, but the fee is ₹1,999."}
    first = page.now
    speak(page, clip("हाँ"))
    assert said(page) == {"who": "C", "text": "हाँ"} and page.now["phase"] == "accept"
    page.send("/undo")
    assert same_plan(page, first)
    page.send("/undo")
    assert same_plan(page, before)


def test_not_what_meena_said(ears):
    page = Page(ears.http)
    speak(page, clip("சரி"))
    assert said(page) == {"who": "meena", "text": "சரி"} and page.now["phase"] == "lender"
    assert page.now["log"][0]["typed"] is False
    page.send("/answer", answer="no")
    assert page.now["heard"] is None  # pressed, so there is nothing to have misheard


def test_typed_words_are_not_shown_as_heard(ears):
    page = Page(ears.http, "judge")
    page.send("/text", text="Yes, but the fee is ₹1,999.")
    assert page.now["heard"]["typed"] is True  # the page then shows only what Midas took from them
    assert page.now["heard"]["understood"] == [{"topic": "frees", "label": "yes", "amount": None}, {"topic": "release_fee", "label": None, "amount": 1_999}]


@pytest.mark.parametrize("silence", ["", " ", " . ", "…"])
def test_silence_asks_once_more_then_offers_typing(ears, silence):
    page = Page(ears.http, "judge")
    plan, say = page.now["plan"], page.now["say"]
    speak(page, clip(silence))
    assert (page.now["fallback"], page.now["heard"], page.now["say"]) == ("again", None, say)  # the question is asked again
    speak(page, clip(silence + " "))
    assert page.now["fallback"] == "type" and page.now["plan"] == plan and page.now["phase"] == "lender"
    speak(page, clip("hello?"))
    assert page.now["fallback"] == "buttons"  # words this time, but not an answer
    speak(page, clip(silence + "  "))
    assert page.now["fallback"] == "again"


def test_silence_from_meena(ears):
    page = Page(ears.http, "judge")
    page.send("/answer", answer="yes", amount=499)
    page.send("/text", text="Haan")
    assert page.now["phase"] == "accept"
    for n, fallback in enumerate(("again", "buttons", "buttons")):  # there is no text box here
        speak(page, clip(" " * n))
        assert page.now["fallback"] == fallback and page.now["phase"] == "accept"


@pytest.mark.parametrize("slow", ["ears", "mind"])
def test_a_long_wait_opens_the_buttons(ears, monkeypatch, slow):
    monkeypatch.setattr(main, "WAIT", 0.3)
    page = Page(ears.http, "judge")
    plan, line = page.now["plan"], "Yes, but the fee is ₹1,999."
    if slow == "mind":
        monkeypatch.setattr(main, "understand", lambda *_: time.sleep(1.5))
    else:
        monkeypatch.setattr(main.sarvam, "hear", lambda *_, **__: time.sleep(1.5))
    began = time.perf_counter()
    speak(page, clip(line))
    assert time.perf_counter() - began < 1.2
    assert page.now["fallback"] == "buttons" and page.now["plan"] == plan and page.now["phase"] == "lender"
    assert said(page) == ({"who": "C", "text": line} if slow == "mind" else None)
    page.send("/answer", answer="yes", amount=499)
    assert page.now["phase"] == "readback"


# ---- describing a loan aloud (Dictate) ----------------------------------------
ONE_LOAN = {"jewel": "chain", "gold_value": None, "owed": "60,000", "deadline_days": 14, "limit": None}
SAID = "I pledged a chain. I owe 60,000, and there are 14 working days left."


def describe(page, audio, ok=200, mime="audio/webm;codecs=opus"):
    r = page.http.post(page.url + "/loan/spoken", content=audio, headers={"Content-Type": mime})
    assert r.status_code == ok, r.text
    return r.json()


@pytest.fixture
def pen(ears):
    """ears, with Dictate working too. pen.reply is what it answers; pen.heard lists what it was sent."""
    pen = N(heard=[], http=ears.http, spent=ears.spent, reply=(f"No no, 50,000. {SAID}", SAID, json.dumps(ONE_LOAN)))

    def transcribe(file, **more):
        pen.heard.append((file, more))
        heard, text, output = pen.reply
        return N(transcript=heard, text=text, output=None if output is None else N(text=output))
    main.sarvam.sdk.dictate = N(transcribe=transcribe)
    return pen


def test_describing_a_loan_fills_the_form_and_nothing_else(pen):
    page = Page(pen.http)
    got = describe(page, clip("describe 1"))
    assert got == {"lender": None, "demand": None, "jewel": "chain", "gold_value": None, "owed": 60_000, "deadline_days": 14,
                   "limit": None, "heard": SAID, "voice": "ready"}
    assert pen.spent() == pytest.approx(29 / 60 * 0.5, abs=1e-3)  # charged like every other clip
    assert pen.http.get(page.url).json() | {"credits_left": 0} == page.now | {"credits_left": 0}


def test_a_number_the_speaker_took_back_is_dropped(pen):
    pen.reply = (pen.reply[0], SAID, json.dumps(ONE_LOAN | {"owed": "50,000", "gold_value": 90_000}))
    got = describe(Page(pen.http), clip("describe 2"))
    assert (got["owed"], got["gold_value"], got["deadline_days"]) == (None, None, 14)


@pytest.mark.parametrize("text, output", [
    ("", None), ("Hello?", None), ("Hello?", "Sorry, no loan here"), ("Hello?", "[1, 2]"), ("Hello?", '{"jewel": {"a": 1}, "owed": [5]}')])
def test_no_loan_in_the_words(pen, text, output):
    pen.reply = (text, text, output)
    page = Page(pen.http)
    describe(page, clip(f"nothing {text} {output}"), 422)
    assert pen.http.get(page.url).json() | {"credits_left": 0} == page.now | {"credits_left": 0}


def test_json_inside_other_words_is_still_read(pen):
    pen.reply = (SAID, SAID, f"```json\n{json.dumps(ONE_LOAN)}\n```")
    assert describe(Page(pen.http), clip("describe 3"))["owed"] == 60_000


def test_untidied_words_are_not_trusted(pen):
    """When Dictate cannot tidy the words, a number the speaker took back is still in them."""
    raw = f"50,000. No no, {SAID}"
    said = N(transcript=raw, text=raw, output=N(text=json.dumps(ONE_LOAN | {"owed": 50_000})), degraded="timeout")
    main.sarvam.sdk.dictate = N(transcribe=lambda **_: said)
    describe(Page(pen.http), clip("describe raw"), 503)


def test_descriptions_count_towards_the_clip_limit(pen, monkeypatch):
    monkeypatch.setattr(store, "CLIPS", 1)
    page = Page(pen.http)
    assert describe(page, clip("describe 4"))["voice"] == "used_up"
    describe(page, clip("describe 5"), 429)
    speak(page, clip("Haan"), 409)
    assert len(pen.heard) == 1


def test_bad_descriptions_cost_nothing(pen):
    page = Page(pen.http)
    for audio, mime, status in ((clip("a", b"<html>"), "audio/webm", 415), (clip("a"), "image/png", 415), (clip("a", size=300), "audio/webm", 400)):
        describe(page, audio, status, mime)
    assert pen.heard == [] and pen.spent() == 0


def test_dictate_down(pen, caplog):
    def broken(**_):
        raise TimeoutError("key 1234 rejected")
    main.sarvam.sdk.dictate = N(transcribe=broken)
    page = Page(pen.http)
    assert "1234" not in str(describe(page, clip("describe 6"), 503)) + caplog.text
    assert pen.http.get(page.url).json() | {"credits_left": 0} == page.now | {"credits_left": 0}


def test_dictate_itself_drops_the_number_meena_took_back():
    """A real answer from Dictate, saved on 26 December, to a generated voice: 50,000, no no, 60,000."""
    client = Sarvam(mode="replay")
    loan = from_voice(client, client.say(MEENA, "ta-IN", "gokul_ta_narration"), 15, "audio/mpeg")
    assert (loan["jewel"], loan["owed"]) == ("chain", 60_000)
    assert [loan[k] for k in ("gold_value", "deadline_days", "limit")] == [None, None, None]


def test_a_line_heard_again_is_cut_where_a_frame_starts():
    """Bulbul's frames are all 384 bytes. Cut anywhere else, the clip may not play."""
    client = Sarvam(mode="replay")
    for text, language, voice in every_line():
        sound = client.say(text, language, voice)
        cut = len(sound) - len(ending(sound))
        assert cut % 384 == 0 and 0.55 <= cut / len(sound) < 0.6
