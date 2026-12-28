"""How well, how fast and for how much Saaras hears the same made-up lender lines in Hindi and Tamil, clean and with people talking behind.

The report, from saved results (free):  uv run python -X utf8 scripts/speech.py
What is not bought yet, and its price:  uv run python -X utf8 scripts/speech.py price
Buy it (say the price and ask first):   SARVAM_MODE=record uv run --with miniaudio --env-file .env python -X utf8 scripts/speech.py buy
The very noisy clips once more, without the list of words Saaras is asked to listen for: the same with "without".

The voices are Bulbul's, not people's, and the noise is mixed in by code, so real calls will score lower. Each call's request ID is saved
with its answer and in the local ledger, so Sarvam's support can trace it. The milliseconds are the whole round trip from our machine: Sarvam reports no time of its own.
Credits are the clip's length at the published price. Only Settings > Usage on the dashboard shows what was charged."""
import array
import io
import json
import math
import random
import sys
import wave
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.main import EXAMPLE, TO_MEENA
from sarvam.client import KEYTERMS, PRICE, NotRecorded, Sarvam
from sarvam.wording import spoken
from scripts.hearing_test import READING, _average, _word_score
from scripts.score import mark, midas

LINES = {  # language: (code, voice, {set of lines: their ids}). Most hold an amount or a number of days
    "Hindi": ("hi-IN", EXAMPLE, {"lender": [1, 4, 5, 11, 12, 13, 16, 20, 22, 25, 27]}),
    "Tamil": ("ta-IN", TO_MEENA, {"lender": [30, 31, 32, 33, 34, 35], "blind": [11, 12, 13], "fresh": [14, 15]})}
NOISE = {"clean": None, "noisy, 10 dB": 10, "very noisy, 0 dB": 0}  # how much louder the lender is than the people behind
RATE = 16_000
RESULTS = ROOT / "data/speech_scores.json"
WITHOUT = ROOT / "data/speech_without_list.json"
LETTERS_A_SECOND = 8


def rows():
    for language, (code, voice, sets) in LINES.items():
        for name, ids in sets.items():
            lines = {x["id"]: x for x in json.loads((ROOT / f"data/{name}_lines.json").read_text(encoding="utf-8"))}
            for i in ids:
                yield {"language": language, "code": code, "voice": voice, "line": f"{name} {i}", **lines[i]}


def power(samples):
    return sum(x * x for x in samples) / len(samples)


def mix(voice, others, db, seed):
    """The voice with the others talking over each other behind it, `db` quieter than it. The same seed gives the same clip."""
    dice = random.Random(seed)
    behind = [0] * len(voice)
    for other in others:
        start = dice.randrange(len(other))
        for i in range(len(voice)):
            behind[i] += other[(start + i) % len(other)]
    scale = math.sqrt(power(voice) / power(behind) / 10 ** (db / 10))
    return array.array("h", (max(-32768, min(32767, round(v + b * scale))) for v, b in zip(voice, behind, strict=True)))


def wav(samples):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(RATE)
        f.writeframes(samples.tobytes())
    return out.getvalue()


def price(client):
    """Credits still to buy, guessing high: the clips' lengths are not known before Bulbul has read them."""
    speech = hearing = 0.0
    replay = Sarvam(client.dir, mode="replay")
    for r in rows():
        text = spoken(r["say"], r["code"])
        try:
            replay.say(text, r["code"], r["voice"])
        except NotRecorded:
            speech += len(text) / 1000 * PRICE["tts_1k"]
        hearing += len(NOISE) * min(29, max(2, len(text) / LETTERS_A_SECOND)) / 60 * PRICE["stt_min"]
    return speech, hearing, READING * len(NOISE) * len(list(rows()))


def buy(client, noises=tuple(NOISE), keyterms=KEYTERMS, results=None):
    import miniaudio  # only here: the results are read without it
    lines, clips, out = list(rows()), {}, []
    for r in lines:
        sound = client.say(spoken(r["say"], r["code"]), r["code"], r["voice"])
        clips[r["language"], r["line"]] = miniaudio.decode(sound, nchannels=1, sample_rate=RATE).samples
    for r in lines:
        voice = clips[r["language"], r["line"]]
        # people speaking the other language, so that no word of theirs could belong to the line
        others = [clips[x["language"], x["line"]] for x in lines if x["language"] != r["language"]]
        for noise in noises:
            db = NOISE[noise]
            samples = voice if db is None else mix(voice, random.Random(r["line"]).sample(others, 4), db, r["line"])
            seconds = len(samples) / RATE
            heard = client.hear(wav(samples), seconds, mime="audio/wav", keyterms=keyterms)
            midas(client, r["question"], heard["text"])  # saved, so that the report is free
            paid = next(x for x in map(json.loads, client.book.read_text(encoding="utf-8").splitlines()) if x.get("request_id") == heard["request_id"])
            out.append({"language": r["language"], "line": r["line"], "noise": noise, "seconds": round(seconds, 2), "ms": paid["ms"],
                        "credits": paid["credits"], "at": paid["at"], "heard": heard["text"], "as": heard["language"]})
    (results or RESULTS).write_text(json.dumps(out, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")


def report(results, client):
    lines = {(r["language"], r["line"]): r for r in rows()}
    table = ["| Speech | Clips | Words heard | Amounts right | Answers right | Wrong yes used | Conditions taken as a plain yes | Wrong amounts | Median | Slowest |",
             "| --- " * 10 + "|"]
    for language in LINES:
        for noise in NOISE:
            of = [x for x in results if (x["language"], x["noise"]) == (language, noise)]
            if not of:
                continue
            tally, scores = Counter(), []
            for x in of:
                r = lines[language, x["line"]]
                mark([tuple(f) for f in r["facts"]], *midas(client, r["question"], x["heard"]), tally)
                scores.append(_word_score(r["say"], x["heard"]))
            ms = sorted(x["ms"] for x in of)
            table.append(f"| {language}, {noise} | {len(of)} | {_average(scores):.0%} | {tally['amounts right']} of {tally['amounts']} | {tally['right']} of {len(of)} | "
                         f"{tally['wrong yes']} | {tally['conditions lost']} | {tally['amounts wrong']} | {ms[len(ms) // 2]} ms | {ms[-1]} ms |")
    return table


def main(job="report"):
    client = Sarvam(ROOT / "recordings")
    if job == "price":
        speech, hearing, reading = price(client)
        print(f"Bulbul {speech:.2f}, Saaras {hearing:.2f}, 105B and Prism {reading:.2f} at most. {speech + hearing + reading:.2f} credits, "
              f"with {client.spent():.2f} in the ledger.")
        return
    if job == "buy":
        client.limit = min(client.limit, client.spent() + sum(price(client)))
        before = client.spent()
        buy(client)
        print(f"{client.spent() - before:.2f} credits spent by our own count.")
    if job == "without":
        client.limit = min(client.limit, client.spent() + 0.8)
        buy(client, list(NOISE)[-1:], [], WITHOUT)
    print("\n".join(report(json.loads((WITHOUT if job == "without" else RESULTS).read_text(encoding="utf-8")), Sarvam(client.dir, mode="replay"))))


if __name__ == "__main__":
    main(*sys.argv[1:])
