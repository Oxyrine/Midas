"""Offline tests for scripts/hearing_test.py using fake WAV clips (0 credits)."""
import json
import wave
from pathlib import Path

import pytest

from api.call import Call
from sarvam.client import BadAnswer, NotRecorded
from scripts import hearing_test

LINES = {row["id"]: row for row in json.loads(Path("data/lender_lines.json").read_text(encoding="utf-8"))}


def _write_wav(path: Path, seconds: float = 1.0, rate: int = 16_000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(seconds * rate))
    return path


class FakeHearingClient:
    """Returns canned transcripts and understand() answers keyed by clip bytes."""

    limit = 50.0

    def __init__(self, responses: dict[bytes, dict]):
        self.responses = responses
        self.by_text = {item["text"]: item for item in responses.values()}

    def spent(self):
        return 0.0

    def hear(self, audio: bytes, seconds: float, language=None, mime: str = "audio/wav", mode: str = "codemix"):
        item = self.responses[audio]
        return {"text": item["text"], "language": "hi-IN"}

    def chat(self, messages, schema, **_):
        payload = json.loads(messages[-1]["content"])
        item = self.by_text[payload["transcript"]]
        return {"facts": [dict(zip(("topic", "answer", "amount", "quote"), f)) for f in item["facts"]]}

    def decide(self, state, questions):
        whole = {"money": {"pushing": 0.05}, "promise": {"reply": 0.05}, "known": {"unknown": 0.05}}
        yes_odds = {"yes": 0.45, "yes_if": 0.45, "needs_approval": 0.05, "no": 0.05, "unclear": 0.0}
        return {
            q: (
                {"choice": "?", "confidence": 0.9, "probabilities": whole[q]}
                if q in whole
                else {"choice": "none", "confidence": 0.9, "probabilities": {"none": 0.9}}
                if q.isdigit()
                else {"choice": "yes", "confidence": 0.9, "probabilities": yes_odds}
            )
            for q in questions
        }


def _make_sample_clips(tmp_path: Path):
    f1 = _write_wav(tmp_path / "speaker1" / "1.wav")
    f11 = _write_wav(tmp_path / "speaker1" / "11.wav")
    f11_fast = _write_wav(tmp_path / "speaker1" / "11-fast.wav")
    f12_fan = _write_wav(tmp_path / "speaker2" / "12-fan.wav")
    # Distinct byte payloads per clip so the fake client can map each clip separately.
    for idx, p in enumerate((f1, f11, f11_fast, f12_fan), 1):
        with wave.open(str(p), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(16_000)
            wav.writeframes((idx.to_bytes(2, "little", signed=True)) * 16_000)

    responses = {
        f1.read_bytes(): {
            "text": LINES[1]["say"],
            "facts": [("joins", "no", -1, LINES[1]["say"])],
        },
        f11.read_bytes(): {
            "text": LINES[11]["say"],
            "facts": [
                ("joins", "no", -1, "Doosre loans hum nahi lete."),
                ("payoff", "info", 20400, "twenty thousand four hundred"),
                ("release_days", "info", 2, "do din mein milega"),
                ("frees", "needs_approval", -1, "Part-release ke liye manager se poochna hoga."),
            ],
        },
        f11_fast.read_bytes(): {
            "text": "Doosre loans nahi. Close twenty thousand. Part-release ke liye manager se poochna hoga.",
            "facts": [
                ("joins", "no", -1, "Doosre loans nahi."),
                ("payoff", "info", 2400, "twenty thousand"),
                ("frees", "needs_approval", -1, "manager se poochna hoga"),
            ],
        },
        f12_fan.read_bytes(): {
            "text": "Haan, fee four thousand nine hundred ninety-nine rupees.",
            "facts": [
                ("frees", "yes", -1, "Haan"),
                ("release_fee", "info", 4999, "four thousand nine hundred ninety-nine rupees"),
            ],
        },
    }
    return responses


def test_hearing_test_with_fake_clips_and_wrong_amount_caught(tmp_path, monkeypatch, capsys):
    responses = _make_sample_clips(tmp_path)
    fake = FakeHearingClient(responses)
    monkeypatch.setattr(hearing_test, "Sarvam", lambda **_: fake)

    exit_code = hearing_test.main([str(tmp_path)])
    out = capsys.readouterr().out

    assert exit_code == 0
    assert "Speakers: 2" in out
    assert "Clips: 4" in out
    assert "Word score:" in out
    assert "Amount score: 2/5" in out
    assert "Wrong amounts: 2 (reached plan: 0)" in out and "caught" not in out  # nothing here shows that a person would notice
    assert "normal" in out and "fast" in out and "fan" in out
    assert "BUG" not in out


def test_uncaught_wrong_amount_is_reported_as_bug(tmp_path, monkeypatch, capsys):
    responses = _make_sample_clips(tmp_path)
    fake = FakeHearingClient(responses)
    monkeypatch.setattr(hearing_test, "Sarvam", lambda **_: fake)

    def broken_lender_says(self, text, facts, typed):
        for f in facts:
            if f["topic"] in ("payoff", "release_fee") and f["amount"] is not None:
                self.rescue.loans[self.loan] = dict(self.rescue.loans[self.loan], **{f["topic"]: f["amount"]})
                self.rescue.known.add((self.loan, f["topic"]))

    monkeypatch.setattr(Call, "lender_says", broken_lender_says)

    exit_code = hearing_test.main([str(tmp_path), "--speakers", "2"])
    out = capsys.readouterr().out

    assert exit_code == 1
    assert "reached plan: 2" in out
    assert "BUG - wrong amounts reached the plan:" in out
    assert "11-fast.wav" in out
    assert "12-fan.wav" in out


def test_empty_folder_exits_nonzero(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hearing_test, "Sarvam", lambda **_: FakeHearingClient({}))
    exit_code = hearing_test.main([str(tmp_path)])
    out = capsys.readouterr().out
    assert exit_code == 1
    assert "No matching clips found." in out


@pytest.mark.parametrize("most, stops_at", [(100, 43.8), (40, 40)])
def test_the_cap_is_for_this_run_and_never_passes_the_credit_limit(tmp_path, monkeypatch, most, stops_at):
    """The ledger already holds earlier work, so a cap on the whole ledger would refuse the first clip."""
    (tmp_path / "recordings").mkdir()
    (tmp_path / "recordings/ledger.jsonl").write_text('{"credits": 33.8}\n', encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("CREDIT_LIMIT", str(most))
    used = []
    monkeypatch.setattr(hearing_test, "evaluate_folder", lambda folder, client, **_: used.append(client.limit) or {"folder": "", "speakers": 1, "clips": 0, "skipped": [], "unfinished": [], "bugs": []})
    hearing_test.main(["voices"])
    assert used == [pytest.approx(stops_at)]


def test_an_unusable_reply_is_a_miss_and_not_the_end_of_the_run(tmp_path, monkeypatch):
    """In the app the answer buttons open, so here the clip counts as not understood."""
    fake = FakeHearingClient(_make_sample_clips(tmp_path))

    def chat(*_, **__):
        raise BadAnswer("{")
    monkeypatch.setattr(fake, "chat", chat)
    report = hearing_test.evaluate_folder(tmp_path, fake)
    assert report["clips"] == 4 and report["amounts_right"] == 0 and not report["bugs"]


def test_a_whatsapp_voice_note_is_read_and_an_unknown_file_is_counted(tmp_path):
    for name in ("1.opus", "2.amr"):
        (tmp_path / name).write_bytes(b"voice")
    report = hearing_test.evaluate_folder(tmp_path, FakeHearingClient({b"voice": {"text": LINES[1]["say"], "facts": []}}))
    assert (report["clips"], report["skipped"]) == (1, ["2.amr"])


@pytest.mark.parametrize("line, heard, least, most", [  # what Saaras wrote for generated voices on 25 and 26 December
    (5, "हाँ, checking के बाद ले सकते हैं।", 1, 1),
    (12, "हाँ, इस scheme में हो सकता है, fee ₹499.", 1, 1),
    (11, "दूसरे loans हम नहीं लटे, normally loan close करना पड़ता है। 20,400, gold 2 दिन में मिलेगा। part-release के लिए manager से पूछना होगा।", 0.9, 1),
    (13, "एच ए एन, लेकिन फी 1999 होगी।", 0, 0.75),  # it spelled "haan" out
    (15, "I still need to ask my manager.", 0.4, 0.8),
    (31, "சரி, நகையை செக் பண்ணிட்டு எடுத்துக்கலாம்.", 0, 0.4),
    (5, "नहीं, दूसरे lenders के loan हम नहीं लेते।", 0, 0.4)])
def test_word_score_compares_across_scripts(line, heard, least, most):
    assert least <= hearing_test._word_score(LINES[line]["say"], heard) <= most


def test_a_line_that_is_only_a_number_has_no_word_score():
    assert hearing_test._word_score(LINES[24]["say"], "₹490.") is None


def test_clips_that_did_not_finish_are_named_and_priced_and_the_rest_are_scored(tmp_path, monkeypatch, capsys):
    fake = FakeHearingClient(_make_sample_clips(tmp_path))
    lost, hear = (tmp_path / "speaker2/12-fan.wav").read_bytes(), fake.hear

    def patchy(audio, *args, **more):
        if audio == lost:
            raise NotRecorded("not saved")
        return hear(audio, *args, **more)
    monkeypatch.setattr(fake, "hear", patchy)
    monkeypatch.setattr(hearing_test, "Sarvam", lambda **_: fake)
    assert hearing_test.main([str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "Clips: 3" in out and "NOT FINISHED, 1 clips" in out and "12-fan.wav (NotRecorded)" in out
