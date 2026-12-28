"""The speech measurements, without a call: the noise is as loud as it says, and the whole run works on a stand-in for Sarvam."""
import array
import base64
import itertools
import json
import sys
from types import SimpleNamespace as N

import pytest

from sarvam.client import Sarvam
from scripts import speech


@pytest.mark.parametrize("db", [10, 0])
def test_the_noise_is_as_loud_as_it_says(db):
    voice = array.array("h", [1000, -1000] * 4000)
    noisy = speech.mix(voice, [array.array("h", [300, 300, -300, -300] * 900), array.array("h", [70, -200, 90] * 700)], db, 1)
    behind = [a - b for a, b in zip(noisy, voice, strict=True)]
    assert speech.power(voice) / speech.power(behind) == pytest.approx(10 ** (db / 10), rel=0.02)
    assert noisy == speech.mix(voice, [array.array("h", [300, 300, -300, -300] * 900), array.array("h", [70, -200, 90] * 700)], db, 1)


def test_a_run_ties_every_clip_to_sarvams_request_id(tmp_path, monkeypatch):
    lines = [r for r in speech.rows() if r["line"] in ("lender 13", "lender 12", "lender 16", "lender 5", "lender 30", "lender 31", "lender 34", "lender 35")]
    ids = iter(range(1000))
    sdk = N(text_to_speech=N(convert=lambda **_: N(audios=[base64.b64encode(b"mp3").decode()])),
            speech_to_text=N(transcribe=lambda **_: N(transcript="हाँ", language_code="hi-IN", request_id=f"r{next(ids)}")))
    sound = itertools.cycle(range(1, len(lines) + 1))  # the same clips again on a second run
    monkeypatch.setitem(sys.modules, "miniaudio", N(decode=lambda *_, **__: N(samples=array.array("h", [next(sound) * 100, -500] * 8000))))
    monkeypatch.setattr(speech, "rows", lambda: iter(lines))
    monkeypatch.setattr(speech, "RESULTS", tmp_path / "scores.json")
    monkeypatch.setattr(speech, "midas", lambda *_: ([], True))
    client = Sarvam(tmp_path, "record", 5, sdk)
    speech.buy(client)
    results = json.loads(speech.RESULTS.read_text(encoding="utf-8"))
    paid = [x for x in map(json.loads, client.book.read_text(encoding="utf-8").splitlines()) if x["kind"] == "stt"]
    assert len(results) == len(paid) == len({x["request_id"] for x in paid}) == len(lines) * len(speech.NOISE)
    assert len(speech.report(results, client)) == 2 + len(speech.LINES) * len(speech.NOISE)
    before = client.book.read_text(encoding="utf-8")
    speech.buy(client)  # a second run pays nothing
    assert client.book.read_text(encoding="utf-8") == before
