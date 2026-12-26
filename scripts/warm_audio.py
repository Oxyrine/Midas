"""Save the sound of every line in the demo and the three judge answers, then have Saaras listen to each one.

See what is missing and what it costs (free):  uv run python -X utf8 -m scripts.warm_audio
Buy what is missing:                           SARVAM_MODE=record uv run --env-file .env python -X utf8 -m scripts.warm_audio
A line already saved is never bought again, so after changing one line only that one is bought.
Aakash reads every new Tamil line before it is bought.
"""
import re
import sys

from api import main
from api.call import LINES, Call, rehearse
from engine.session import heard_numbers
from sarvam.client import PRICE, NotRecorded, Sarvam
from sarvam.wording import spoken

LETTERS_A_SECOND = 8  # slower than anyone talks, so the cost of listening is never guessed too low


def every_line():
    """{(what Bulbul reads, language, voice): what it means}, in the order they are heard."""
    lines = {}

    class Listening(Call):
        def _speak(self, to, text, meaning, language="hi-IN"):
            super()._speak(to, text, meaning, language)
            said.append(self.say[-1])
    for start, answers in [("meena", LINES["demo"])] + [("judge", [x]) for x in LINES["judge"]]:
        said = []
        call = Listening(start)
        if start == "meena":
            call.go()
        rehearse(call, answers)
        # a line that _tell joined to the one before it is only ever heard whole
        whole = [x for x, after in zip(said, said[1:] + [{"text": ""}], strict=True) if not after["text"].startswith(x["text"] + " ")]
        for x in whole:
            voice = main.TO_MEENA if x["to"] == "meena" else main.TO_LENDER
            lines[spoken(x["text"], x["language"]), x["language"], voice] = x["meaning"]
    for x in LINES["demo"] + LINES["judge"]:
        lines[spoken(x["say"], x["language"]), x["language"], main.EXAMPLE] = x.get("meaning", x["say"])
    return lines


def amounts(text):
    return {int(n.replace(",", "")) for n in re.findall(r"₹(\d[\d,]*\d|\d)", text)}


def run():
    s, wrong, missing = Sarvam(), [], 0.0
    before = s.spent()
    for (text, language, voice), meaning in every_line().items():
        seconds = min(29, max(2, len(text) / LETTERS_A_SECOND))
        try:
            voiced = False
            sound = s.say(text, language, voice)
            voiced = True
            heard = s.hear(sound, seconds, language, "audio/mpeg")["text"]
        except NotRecorded:
            cost = (0 if voiced else len(text) / 1000 * PRICE["tts_1k"]) + seconds / 60 * PRICE["stt_min"]
            missing += cost
            print(f"{'NOT LISTENED TO' if voiced else 'NOT SAVED'} {cost:.2f}  {voice}\n  {text}\n  {meaning}")
            continue
        lost = amounts(meaning) - set(heard_numbers(heard))
        wrong += [text] if lost else []
        print(f"{'WRONG, no ' + str(lost) if lost else 'ok'}  {voice}\n  {text}\n  heard: {heard}")
    print(f"\n{missing:.2f} credits still to buy. {s.spent() - before:.2f} spent now, {s.spent():.2f} in the ledger.")
    return 1 if wrong or missing else 0


if __name__ == "__main__":
    sys.exit(run())
