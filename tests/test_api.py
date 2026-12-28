import json
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main, store
from sarvam.client import Sarvam
from sarvam.wording import spoken

LINES = json.loads(Path("data/lines.json").read_text(encoding="utf-8"))
MEENA_FORM = {"cash": 25_000, "loans": [
    {"owed": 150_000, "deadline": 14, "limit": 85, "jewels": [{"name": "necklace", "value": 150_000, "must_keep": True}]},
    {"owed": 60_000, "deadline": 14, "limit": 85, "jewels": [{"name": "chain", "value": 60_000}]},
    {"owed": 20_000, "deadline": 60, "limit": 85, "jewels": [{"name": "bangle1", "value": 30_000}, {"name": "bangle2", "value": 30_000}]}]}


class Page:
    """Does what the browser does: sends the step it can see, and a new turn_id for each click."""
    def __init__(self, http, start="meena"):
        self.http, self.n = http, 0
        self.now = http.post("/api/sessions", json={"start": start}).json()
        self.url = f"/api/sessions/{self.now['id']}"

    def send(self, path, method="POST", ok=200, **body):
        self.n += 1
        body = {"turn_id": f"turn-{self.n:04}", "step": self.now["step"]} | body
        r = self.http.request(method, self.url + path, json=body)
        assert r.status_code == ok, r.text
        if ok == 200:
            self.now = r.json()
        return r.json()


class Down(Sarvam):
    """Sarvam with the Wi-Fi off."""
    def _call(self, *a, **k):
        raise TimeoutError("Sarvam key 1234 rejected")


@pytest.fixture
def http(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    return TestClient(main.app, raise_server_exceptions=False)


def play(page, lines):
    """Type the demo: the lenders' lines, "haan" to a read-back, and Meena's yes to everything."""
    lines, cash = list(lines), []
    while True:
        phase = page.now["phase"]
        if phase == "readback":
            page.send("/text", text="Haan")
        elif phase == "accept":
            page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
        elif phase == "pause":
            page.send("/text", text="சரி, கேளுங்க")
        elif phase == "lender" and lines:
            page.send("/text", text=lines.pop(0)["say"])
            continue
        else:
            return cash + [page.now["plan"]["cash_now"]]
        if page.now["phase"] in ("lender", "done"):
            cash.append(page.now["plan"]["cash_now"])


def test_typed_demo_with_real_saved_answers(http):
    page = Page(http)
    assert page.now["plan"]["cash_now"] == 500 and page.now["mode"] == "replay" and page.now["simulated"] is True
    page.send("/go")
    for line, cash in zip(LINES["demo"], (9_000, 9_000, 20_400, 20_400, 9_499), strict=True):
        play(page, [line])
        assert page.now["fallback"] is None and page.now["plan"]["cash_now"] == cash, line
    assert page.now["phase"] == "done" and page.now["plus"] == []


@pytest.mark.parametrize("n, cash, status", [(0, 10_999, "estimate"), (1, 20_400, "partly_fixed"), (2, 20_400, "waiting_for_manager")])
def test_judge(http, n, cash, status):
    page = Page(http, "judge")
    play(page, [LINES["judge"][n]])
    assert (page.now["plan"]["cash_now"], page.now["status"], page.now["phase"]) == (cash, status, "done")
    page.send("/restart")
    assert page.now["phase"] == "lender" and page.now["plan"]["cash_now"] == 20_400


def test_same_turn_counts_once(http):
    page = Page(http)
    first = page.send("/go")
    body = {"turn_id": "turn-0001", "step": 0}
    assert http.post(page.url + "/go", json=body).json() == first
    r = http.post(page.url + "/go", json=body | {"turn_id": "turn-other"})
    assert r.status_code == 409 and r.json()["page"] == first == http.get(page.url).json()


def test_two_clicks_at_once(http):
    page, got = Page(http), []
    together = threading.Barrier(6)

    def click(i):
        together.wait()
        got.append(http.post(page.url + "/go", json={"turn_id": f"click-{i:04}", "step": 0}).status_code)
    threads = [threading.Thread(target=click, args=(i,)) for i in range(6)]
    [t.start() for t in threads], [t.join() for t in threads]
    assert sorted(got) == [200] + [409] * 5 and http.get(page.url).json()["step"] == 1


def test_sarvam_down_never_stops_the_call(http, monkeypatch, caplog):
    monkeypatch.setattr(main, "sarvam", Down(mode="replay"))
    page = Page(http, "judge")
    page.send("/text", text="Haan, fee 499")
    assert page.now["fallback"] == "buttons" and page.now["phase"] == "lender"
    assert "1234" not in caplog.text and "499" not in caplog.text
    page.send("/answer", answer="yes", amount=499)
    page.send("/text", text="haan")
    page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
    assert page.now["plan"]["cash_now"] == 9_499
    assert http.get(page.now["say"][0]["audio"]).status_code == 503


class Moody(Sarvam):
    """Live Sarvam as it was on 27 December: to lender B's line it gave one refusal of the two."""
    asked = 0

    def chat(self, *_, **__):
        self.asked += 1
        return {"facts": [{"topic": "takes", "answer": "no", "amount": -1, "quote": "extra gold"}]}

    def decide(self, *_):
        raise TimeoutError


@pytest.mark.parametrize("start, lines, cash", [("meena", LINES["demo"], 9_499)] + [
    ("judge", [x], cash) for x, cash in zip(LINES["judge"], (10_999, 20_400, 20_400), strict=True)])
def test_example_answers_go_the_same_way_every_time(http, monkeypatch, start, lines, cash):
    moody = Moody(mode="live")
    monkeypatch.setattr(main, "sarvam", moody)
    page = Page(http, start)
    if start == "meena":
        page.send("/go")
    play(page, lines)
    assert page.now["plan"]["cash_now"] == cash and page.now["phase"] == "done" and not moody.asked


def test_other_words_and_an_example_said_out_of_place_still_go_to_sarvam(http, monkeypatch):
    moody = Moody(mode="live")
    monkeypatch.setattr(main, "sarvam", moody)
    page = Page(http)
    page.send("/go")
    page.send("/text", text=LINES["demo"][3]["say"])  # B's line, to A, about combining: nothing is saved for that
    asked = moody.asked
    page.send("/text", text="Nahi, extra gold nahi lenge")
    assert 0 < asked < moody.asked


@pytest.mark.parametrize("word, label", [("sure", "yes"), ("No.", "no")])
def test_a_plain_answer_needs_no_ai(http, monkeypatch, word, label):
    monkeypatch.setattr(main, "sarvam", Down(mode="replay"))
    page = Page(http)
    page.send("/go")
    page.send("/text", text=word)
    said = page.now["answers"][-1]
    assert page.now["fallback"] is None and (said["loan"], said["topic"], said["label"]) == ("A", "joins", label)


def test_a_plain_yes_is_no_answer_to_how_much(http, monkeypatch):
    page = Page(http, "judge")
    page.send("/text", text="yes")  # to letting a bangle out, so Midas asks the fee next
    assert page.now["asking"] == "release_fee" and page.now["fallback"] is None
    monkeypatch.setattr(main, "sarvam", Down(mode="replay"))
    page.send("/text", text="yes")
    assert page.now["asking"] == "release_fee" and page.now["fallback"] == "buttons"
    before = page.now["plan"]["cash_now"]
    page.send("/text", text="499")
    assert page.now["phase"] == "readback" and page.now["plan"]["cash_now"] == before  # a bare number is still read back first
    page.send("/text", text="450")
    page.send("/text", text="haan")
    assert page.now["phase"] == "accept" and [w["amount"] for w in page.now["waiting"]] == [450]


def test_blocked_yes_changes_nothing(http):
    page = Page(http, "judge")
    before = page.now["plan"]
    page.send("/text", text="Yes yes madam, no problem at all, first you transfer the money.")
    assert page.now["fallback"] == "buttons" and page.now["plan"] == before and page.now["answers"][-1]["label"] != "yes"


def test_buttons_for_a_number(http):
    page = Page(http, "judge")
    page.send("/answer", answer="yes")
    assert page.now["asking"] == "release_fee"
    page.send("/answer", ok=422, answer="maybe")
    page.send("/answer", amount=499)
    assert page.now["phase"] == "readback" and page.now["waiting"][0]["amount"] == 499


def test_whole_demo_by_buttons(http):
    """Nothing here needs Sarvam."""
    page = Page(http)
    page.send("/go")
    frees = iter(["needs_approval", "yes"])
    for _ in range(12):
        play(page, [])
        if page.now["phase"] == "done":
            break
        loan, topic = page.now["speaking_to"], page.now["asking"]
        page.send("/answer", **{"joins": {"answer": "no"}, "takes": {"answer": "yes_if" if loan == "A" else "no"},
                                "release_fee": {"amount": 499}, "release_days": {"amount": 2}}.get(topic)
                  or {"answer": next(frees)})
    assert page.now["phase"] == "done" and page.now["plan"]["cash_now"] == 9_499 and page.now["plus"] == []


def test_meena_says_something_else(http):
    page = Page(http)
    page.send("/text", text="ennoda peru Meena")
    assert page.now["phase"] == "start" and page.now["fallback"] == "buttons"
    page.send("/text", text="ஆமா")
    assert page.now["phase"] == "lender" and page.now["fallback"] is None


def test_read_back_says_no(http):
    page = Page(http, "judge")
    page.send("/answer", answer="yes", amount=490)
    page.send("/text", text="nahi")
    assert page.now["phase"] == "lender" and page.now["asking"] == "release_fee" and page.now["waiting"] == []


def test_undo_and_written(http):
    page = Page(http, "judge")
    play(page, [LINES["demo"][4]])
    plan = page.now["plan"]
    while page.now["next"]["action"] == "get_written":
        asked = {"loan": page.now["next"]["loan"], "what": page.now["next"]["topic"]}
        if asked["loan"] == "A":  # its yes was "after checking", so its paper has to settle that
            page.send("/written", ok=409, **asked)
        page.send("/written", **asked, condition_met=asked["loan"] == "A")
    assert page.now["status"] == "ready_to_start"
    page.send("/undo")
    assert page.now["status"] == "estimate" and page.now["plan"] == plan
    assert page.send("/written", ok=409, loan="B", what="anything")["page"]["step"] == page.now["step"]


def test_household(http):
    page = Page(http)
    page.send("/household", "PUT", **MEENA_FORM)
    assert page.now["opening"] == {"one_by_one": 31_500, "together": -500}
    form = json.loads(json.dumps(MEENA_FORM))
    for loan in form["loans"]:
        del loan["limit"]
    page.send("/household", "PUT", **form)
    assert [x["limit"] for x in page.now["loans"].values()] == [85, 85, 85]
    form["loans"][0]["owed"] = 450_000
    page.send("/household", "PUT", **form)
    assert page.now["loans"]["A"]["limit"] == 75


def broken(change):
    form = json.loads(json.dumps(MEENA_FORM))
    change(form)
    return form


@pytest.mark.parametrize("change", [
    lambda f: f["loans"].append(f["loans"][0]), lambda f: f["loans"].clear(), lambda f: f["loans"][0]["jewels"].clear(),
    lambda f: f["loans"][0].update(jewels=[{"name": f"j{i}", "value": 1} for i in range(4)]),
    lambda f: f["loans"][2]["jewels"][1].update(name="Bangle1 "), lambda f: f["loans"][0]["jewels"][0].update(value=0),
    lambda f: f["loans"][0].update(limit=86), lambda f: f["loans"][0].update(limit=0), lambda f: f["loans"][0].update(owed=0),
    lambda f: f["loans"][0].update(owed=10**9), lambda f: f["loans"][0].update(owed=1.5), lambda f: f.update(cash=-1),
    lambda f: f.update(cash=True), lambda f: f["loans"][0]["jewels"][0].update(name=" "), lambda f: f["loans"][0].update(frees=True),
    lambda f: f["loans"][0]["jewels"][0].update(name="x" * 31)])
def test_household_rejects(http, change):
    Page(http).send("/household", "PUT", ok=422, **broken(change))


@pytest.fixture
def said(http, monkeypatch):
    """What Bulbul was asked to say, and in whose voice."""
    said = []

    class Voice(Sarvam):
        def say(self, text, language, speaker, pace=1.0):
            said.append((text, language, speaker))
            return b"mp3"
    monkeypatch.setattr(main, "sarvam", Voice(mode="replay"))
    return said


def test_audio_only_for_registered_sentences(http, said):
    page = Page(http)
    page.send("/go")
    line = page.now["say"][1]
    r = http.get(line["audio"])
    assert r.content == b"mp3" and r.headers["content-type"] == "audio/mpeg" and said == [(line["text"], "hi-IN", main.TO_LENDER)]
    assert http.get("/audio/" + "0" * 24 + ".mp3").status_code == 404 and len(said) == 1


def test_each_speaker_has_a_voice(http, said):
    """Midas to a lender, Midas to Meena, and the example lender. Tamil amounts are shown in figures and spoken in Tamil."""
    page = Page(http, "judge")
    http.get(page.now["say"][0]["audio"])
    page.send("/text", text=LINES["demo"][4]["say"])
    play(page, [])
    line = page.now["say"][0]
    http.get(line["audio"])
    assert "₹9,499" in line["text"]
    assert [(language, voice) for _, language, voice in said] == [("hi-IN", main.TO_LENDER), ("ta-IN", main.TO_MEENA)]
    assert "9,499 ரூபாய்" in said[1][0] and "₹" not in said[1][0]
    assert len({main.TO_LENDER, main.TO_MEENA, main.EXAMPLE}) == 3


def test_every_example_answer_can_be_heard(http, said):
    for group, lines in LINES.items():
        for i, line in enumerate(lines):
            assert http.get(f"/audio/{group}-{i}.mp3").content == b"mp3"
            assert said[-1] == (spoken(line["say"], line["language"]), line["language"], main.EXAMPLE)
            assert bool(line.get("meaning")) == (line["language"] != "en-IN"), line["say"]
    assert http.get("/audio/demo-9.mp3").status_code == 404 and len(said) == 8


def test_one_session_cannot_buy_endless_speech(http):
    """Every edit of the family makes new sentences, and each new sentence costs credits."""
    page, sounds, silent = Page(http), set(), 0
    for i in range(50):
        page.send("/household", "PUT", cash=0, loans=[
            {"owed": 90_000 + i, "deadline": 9, "limit": 85, "jewels": [{"name": "ring", "value": 100_000}]}])
        page.send("/household", "PUT", cash=90_000, loans=[
            {"owed": 90_000 + i, "deadline": 9, "limit": 85, "jewels": [{"name": "ring", "value": 100_000}]}])
        page.send("/go")
        for line in page.now["say"]:
            assert line["text"]
            silent += line["audio"] is None
            sounds |= {line["audio"]} - {None}
    assert len(sounds) == store.SOUNDS and silent > 0


def test_limits(http, monkeypatch):
    page = Page(http, "judge")
    asked = []
    monkeypatch.setattr(main, "understand", lambda *a: asked.append(a) or ([], True))
    for _ in range(27):
        page.send("/text", text="hello?")
        assert page.now["fallback"] == "buttons"
    assert len(asked) == 25  # after that the buttons still work, and cost nothing
    for _ in range(store.PER_HOUR - 1):
        assert http.post("/api/sessions", json={"start": "judge"}).status_code == 200
    assert http.post("/api/sessions", json={"start": "judge"}).status_code == 429
    assert http.get(page.url).status_code == 200


def test_bad_requests(http):
    page = Page(http)
    assert http.get("/api/sessions/nope").status_code == 404
    page.send("/text", ok=422, text="x" * 501)
    page.send("/text", ok=422, text="   ")
    page.send("/go", ok=422, turn_id="x")
    page.send("/go", ok=422, extra=1)
    assert http.post(page.url + "/text", content=b"x" * 3_000_000).status_code == 413
    assert http.post(page.url + "/text", content=iter([b"x" * 100])).status_code == 411  # no length given
    both = {"Transfer-Encoding": "chunked", "Content-Length": "10"}  # the server would believe the first and ignore the second
    assert http.post(page.url + "/text", content=b"x" * 10, headers=both).status_code == 411
    assert http.get(page.url).json()["step"] == 0


def test_sessions_expire(http, monkeypatch):
    page = Page(http)
    now = store.time.monotonic()
    monkeypatch.setattr(store.time, "monotonic", lambda: now + 59 * 60)
    assert http.get(page.url).status_code == 200  # looking keeps it alive
    monkeypatch.setattr(store.time, "monotonic", lambda: now + 120 * 60)
    assert http.get(page.url).status_code == 404


def test_headers_and_health(http):
    r = http.get("/api/health")
    assert r.json() == {"ok": True, "mode": "replay", "credits": r.json()["credits"]} and isinstance(r.json()["credits"], bool)
    h = r.headers
    assert "default-src 'self'" in h["content-security-policy"] and "media-src 'self' blob:" in h["content-security-policy"]
    assert "unsafe" not in h["content-security-policy"]
    assert h["permissions-policy"] == "microphone=(self), camera=(), geolocation=()" and h["x-content-type-options"] == "nosniff"
    assert "max-age" in h["strict-transport-security"] and h["cache-control"] == "no-store"


def test_a_returning_visitor_gets_the_newest_page_and_pictures(http):
    assert http.get("/").headers["cache-control"] == "no-cache"  # keep a copy, but ask if it is still the newest
    assert http.get("/favicon.svg").headers["cache-control"] == "no-cache"
    assert "cache-control" not in http.get("/assets/index-abc123.js").headers  # a new build gives these new names
    assert http.get("/docs").status_code == 404 and http.get("/openapi.json").status_code == 404
    ids = {http.post("/api/sessions", json={"start": "meena"}).json()["id"] for _ in range(5)}
    assert len(ids) == 5 and all(len(i) >= 22 for i in ids)


def test_visitors_are_told_apart(http, monkeypatch, caplog):
    """On Render everyone arrives through its proxy. Elsewhere that header is only something a visitor typed."""
    def starts(ip, **more):
        return http.post("/api/sessions", json={"start": "meena"}, headers={"CF-Connecting-IP": ip, **more}).status_code
    monkeypatch.setattr(store, "PER_HOUR", 2)
    monkeypatch.setenv("RENDER", "true")
    assert [starts("203.0.113.7") for _ in range(3)] == [200, 200, 429]
    assert starts("203.0.113.7", **{"X-Forwarded-For": "198.51.100.1"}) == 429
    assert starts("203.0.113.8") == 200
    assert [starts(f"2001:db8:1:2::{n}") for n in (1, 2, 3)] == [200, 200, 429]  # one home owns the whole /64
    assert starts("2001:db8:1:3::1") == 200
    assert not caplog.records
    assert starts("not an address") == 200
    assert "share one hourly count" in caplog.text
    monkeypatch.delenv("RENDER")
    assert [starts(f"203.0.113.{n}") for n in (20, 21, 22)] == [200, 429, 429]  # one was used by "not an address"
