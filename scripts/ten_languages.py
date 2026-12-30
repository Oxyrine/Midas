"""Checks on the ten languages, one paid job each. Every answer is saved, so a finished job is free to run again.

What is not bought yet, and its price:  uv run python -X utf8 scripts/ten_languages.py price
Buy one job (say the price first):      SARVAM_MODE=record uv run --env-file .env python -X utf8 scripts/ten_languages.py <job>
The report, from saved answers (free):  uv run python -X utf8 scripts/ten_languages.py replies

meanings  Sarvam 105B puts our wording back into English, so that somebody who reads only English can see where it drifted.
sound     Bulbul reads the 15 questions most visitors hear in each language.
listen    Saaras writes down what it hears in them.
replies   8 made-up lender answers in each new language: read by Bulbul, heard by Saaras, understood the way the site does it, and typed.
loans     One loan described aloud in each new language.

The voices are Bulbul's, not people's, and we wrote every line, so this is a machine test. No speaker has checked these languages."""
# ruff: noqa: B023 - each step is run before the loop moves on
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from api.main import VOICES
from sarvam.client import PRICE, BadAnswer, NotRecorded, Sarvam
from sarvam.intake import NoLoan, from_voice
from sarvam.letter import LANGUAGES
from sarvam.understand import plain_fact, understand
from sarvam.wording import ALL, FILES, OBJECTS, OWN, PLAIN, spoken
from scripts.hearing_test import READING, _word_score
from scripts.score import mark

LINES = json.loads((ROOT / "data/language_lines.json").read_text(encoding="utf-8"))
ANSWERS = [  # what each language's eight lines say, in order: the question, and the one fact in the reply
    ("joins", "yes", -1), ("joins", "needs_approval", -1), ("frees", "no", -1), ("frees", "yes_if", -1), ("takes", "unclear", -1),
    ("payoff", "info", 20_400), ("release_days", "info", 2), ("release_fee", "info", 499)]
LOAN = {"jewel": "bangle", "owed": 60_000, "gold_value": 90_000, "deadline_days": 14}
MOST = {"meanings": 2, "sound": 18, "listen": 8, "replies": 13, "loans": 3}  # credits agreed for each job, and never more
LETTERS_A_SECOND = 8  # slower than anyone talks, so the cost of listening is never guessed too low


def seconds(text):
    return min(29, max(2, len(text) / LETTERS_A_SECOND))


def questions():
    """(language, topic, words) of the lines most visitors hear. They must be the call's own words, or their sound is never found again."""
    for code in ["en-IN", *LANGUAGES]:
        ask = OWN[code]
        for topic in ("hello", "payoff", "join_fee", "release_days"):
            yield code, topic, ask[topic]
        for every in ALL[code] if code != "hi-IN" else ("saare", "teeno"):  # Hindi questions are in Roman letters
            yield code, "joins", ask["joins"].format(all=every)
        for topic in ("takes", "frees", "release_fee"):
            for kind in ("bangle", "necklace", "chain"):
                words = "en-IN" if code == "hi-IN" else code
                thing = OBJECTS[words].get(kind, kind)
                yield code, topic, ask[topic].format(jewel=thing, jewel_obj=thing, jewel_plain=PLAIN[words].get(kind, kind))


def meanings(s):
    for code in LANGUAGES:
        lines = [(f"{part}.{key}", line) for part in ("ask", "tell", "screen") for key, line in FILES[code].get(part, {}).items()]
        for start in range(0, len(lines), 16):
            some = lines[start:start + 16]
            wanted = [{"role": "system", "content": f"Translate each {LANGUAGES[code][0]} line into plain English, literally. Keep every {{blank}} as it is. "
                       "These are the words of an app about gold loans: questions to a lender, news for a borrower, and buttons. "
                       "Reply with JSON: the English of each line under its own name."},
                      {"role": "user", "content": json.dumps(dict(some), ensure_ascii=False)}]
            # one named field for each line. A list lets 105B run on to its limit, and with no schema it thinks until nothing is left
            shape = {"type": "object", "additionalProperties": False, "required": [key for key, _ in some], "properties": {key: {"type": "string"} for key, _ in some}}
            # it sometimes gives a line back as it was, so the second time every name asks for English
            named = {key: f"{key}_in_english" for key, _ in some}
            again = [{"role": "system", "content": wanted[0]["content"].replace("under its own name", "under its own name with _in_english after it")}, wanted[1]]
            shape_again = {"type": "object", "additionalProperties": False, "required": list(named.values()), "properties": {x: {"type": "string"} for x in named.values()}}

            def english():
                said = s.chat(wanted, shape, max_tokens=1200)
                echoed = sum(not line.isascii() for line in said.values()) > 2
                if echoed:
                    better = s.chat(again, shape_again, max_tokens=1200)
                    said = {key: better[named[key]] for key in said}
                return said
            size = len(json.dumps(wanted, ensure_ascii=False).encode()) / 3
            yield size / 1e6 * PRICE["in_1m"] + 500 / 1e6 * PRICE["out_1m"], english, lambda said: [
                print(f"{code} {key}\n  {line}\n  {said[key]}") for key, line in some]


def sound(s):
    for code, _, line in questions():
        text = spoken(line, code)
        yield len(text) / 1000 * PRICE["tts_1k"], lambda: s.say(text, code, VOICES[code]), lambda _: None


def listen(s):
    for code, topic, line in questions():
        text = spoken(line, code)

        def ears():
            return s.hear(s.say(text, code, VOICES[code]), seconds(text), code, "audio/mpeg")["text"]
        yield seconds(text) / 60 * PRICE["stt_min"], ears, lambda heard: print(f"{_word_score(text, heard) or 0:4.0%} {code} {topic}\n  {text}\n  {heard}")


def reply(s, code, question, words, clip=None):
    """The same steps as api/main.py: hear, once more if the language is a wrong guess, then plain words, then 105B and Prism."""
    may_be = (code, code, "hi-IN", "en-IN")
    guess = None
    if clip:
        heard = s.hear(clip, seconds(words), mime="audio/mpeg")
        guess = heard["language"]
        if guess not in (None, *may_be):
            heard = s.hear(clip, seconds(words), code, "audio/mpeg")
        words = heard["text"]
    if plain := plain_fact(question, words):
        return [plain], True, words, guess
    try:
        return *understand(s, question, words, may_be), words, guess
    except (ValueError, NotRecorded) as e:  # 105B broke off, so on the site the buttons open. Such an answer is paid for but never saved
        if isinstance(e, NotRecorded) and not clip:
            raise
        return [], False, words, guess


def replies(s):
    table = {(code, how): Counter() for code in LINES for how in ("spoken", "typed")}
    for code, of in LINES.items():
        for (topic, answer, amount), line in zip(ANSWERS, of["say"], strict=True):
            text = spoken(line, code)
            for how in ("spoken", "typed"):
                def ears():
                    return reply(s, code, topic, text if how == "spoken" else line, s.say(text, code, of["voice"]) if how == "spoken" else None)

                def score(got):
                    facts, agreed, words, guess = got
                    used = [(f["topic"], f["answer"], -1 if f["amount"] is None else f["amount"]) for f in facts]
                    if not mark([(topic, answer, amount)], used, agreed, table[code, how]):
                        print(f"MISS {code} {how}, {topic} should be {answer} {amount}\n  {line}\n  {words} (as {guess})\n  {used}{'' if agreed else ' NOT USED'}")
                yield (len(text) / 1000 * PRICE["tts_1k"] + seconds(text) / 60 * PRICE["stt_min"] if how == "spoken" else 0) + READING, ears, score
    yield 0, lambda: None, lambda _: print("\n".join(report(table)))


def report(table):
    rows = ["| Language | Answers | Right | Wrong yes used | Conditions taken as a plain yes | Amounts right | Wrong amounts | Buttons opened instead |", "| --- " * 8 + "|"]
    return rows + [f"| {LANGUAGES[code][0]}, {how} | {t['replies']} | {t['right']} | {t['wrong yes']} | {t['conditions lost']} | {t['amounts right']} of {t['amounts']} | "
                   f"{t['amounts wrong']} | {t['buttons opened']} |" for (code, how), t in table.items()]


def loans(s):
    for code, of in LINES.items():
        text = spoken(of["loan"], code)

        def ears():
            try:
                return from_voice(s, s.say(text, code, of["voice"]), seconds(text), "audio/mpeg")
            except (NoLoan, ValueError) as e:
                return {"heard": type(e).__name__}
        yield len(text) / 1000 * PRICE["tts_1k"] + seconds(text) / 60 * PRICE["dictate_min"], ears, lambda got: print(
            f"{sum(got.get(k) == v for k, v in LOAN.items())} of 4  {code}  wrong: { {k: got.get(k) for k, v in LOAN.items() if got.get(k) not in (v, None)} }\n  {text}\n  {got['heard']}")


def missing(job):
    total = 0
    for cost, get, _ in JOBS[job](Sarvam(ROOT / "recordings", mode="replay")):
        try:
            get()
        except NotRecorded:
            total += cost
    return total


JOBS = {"meanings": meanings, "sound": sound, "listen": listen, "replies": replies, "loans": loans}


def main(job="price"):
    s = Sarvam(ROOT / "recordings")
    if job == "price":
        for name in JOBS:
            print(f"{name}: {missing(name):.2f} credits, {MOST[name]} agreed")
        return print(f"{s.spent():.2f} in the ledger")
    before = s.spent()
    s.limit = min(s.limit, before + MOST[job])
    for _, get, show in JOBS[job](s):
        try:
            show(get())
        except (NotRecorded, BadAnswer) as e:
            print(type(e).__name__, e)
    print(f"{s.spent() - before:.2f} credits spent now, {s.spent():.2f} in the ledger")


if __name__ == "__main__":
    main(*sys.argv[1:])
