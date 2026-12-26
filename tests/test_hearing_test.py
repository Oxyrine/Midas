"""Offline tests for scripts/hearing_test.py using fake WAV clips (0 credits)."""
import json
import wave
from pathlib import Path

from api.call import Call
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

    def __init__(self, responses: dict[bytes, dict]):
        self.responses = responses
        self.by_text = {item["text"]: item for item in responses.values()}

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
    assert "Wrong amounts caught before plan: 2/2 (reached plan: 0)" in out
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
