"""Save the sound of every line in the demo and the three judge answers, then have Saaras listen to each one.

See what is missing and what it costs (free):  uv run python -X utf8 -m scripts.warm_audio
Buy what is missing:                           SARVAM_MODE=record uv run --env-file .env python -X utf8 -m scripts.warm_audio
A line already saved is never bought again, so after changing one line only that one is bought.
Aakash reads every new Tamil line before it is bought.
"""
import copy
import re
import sys

from api import main
from api.call import LINES, Call, rehearse
from engine.session import heard_numbers
from sarvam.client import KEYTERMS, PRICE, NotRecorded, Sarvam
from sarvam.understand import DOING
from sarvam.wording import spoken

LETTERS_A_SECOND = 8  # slower than anyone talks, so the cost of listening is never guessed too low


def every_line():
    """{(what Bulbul reads, language, voice): what it means}, in the order they are heard."""
    lines, soothing = {}, []

    class Listening(Call):
        def _speak(self, to, text, meaning, language="hi-IN"):
            super()._speak(to, text, meaning, language)
            said.append(self.say[-1])

        def go(self, *args, **kw):
            self.meena_first("pause")
            super().go(*args, **kw)

        def decide(self, *args, **kw):
            self.meena_first("accept")
            super().decide(*args, **kw)

        def meena_first(self, phase):
            """Before Meena decides, what Midas says if she asks or worries instead."""
            so_far = len(said)
            for kind in DOING[phase][2] if self.phase == phase else []:
                if kind not in ("yes", "no"):
                    unsure = copy.deepcopy(self)
                    unsure.aside(kind, "?", typed=True)
                    soothing.extend(unsure.say)
            del said[so_far:]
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
    replies = []
    for n in range(len(LINES["demo"])):  # the demo family again: each question, and what Midas says when the reply is no answer
        said = []
        call = Listening("meena")
        call.go()
        rehearse(call, LINES["demo"][:n])
        for kind in [*DOING["lender"][2], "sure"]:
            if kind not in ("yes", "no", "dont_know"):
                copy.deepcopy(call).aside(kind, "?", typed=True)
        replies += said
    said = replies
    call = Listening("judge")
    call.lender_says("Yes", [{"topic": "frees", "answer": "yes", "amount": None}], typed=True)
    copy.deepcopy(call).aside("details", "?", typed=True)
    call.aside("dont_know", "?", typed=True)  # "I need the exact number"
    call.lender_says("499", [{"topic": "release_fee", "answer": "info", "amount": 499}], typed=True)
    call.tries.clear()
    call.readback(False)  # "sorry, please tell me again"
    for x in [x for x in said if x["to"] != "meena"] + soothing:
        lines[spoken(x["text"], x["language"]), x["language"], main.TO_MEENA if x["to"] == "meena" else main.TO_LENDER] = x["meaning"]
    for x in LINES["demo"] + LINES["judge"]:
        lines[spoken(x["say"], x["language"]), x["language"], main.EXAMPLE] = x.get("meaning", x["say"])
    return lines


def amounts(text):
    return {int(n.replace(",", "")) for n in re.findall(r"₹(\d[\d,]*\d|\d)", text)}


def ending(sound):
    """The last 45% of an MP3, cut where a frame starts: every frame begins with the same three bytes as the first.
    In a long line Saaras once wrote a spoken 10,999 as 10990. Hearing the ending alone, it wrote 10,999."""
    return sound[sound.index(sound[:3], int(len(sound) * 0.55)):]


def run():
    s, wrong, missing = Sarvam(), [], 0.0
    before = s.spent()
    for (text, language, voice), meaning in every_line().items():
        seconds = min(29, max(2, len(text) / LETTERS_A_SECOND))
        try:
            voiced = False
            sound = s.say(text, language, voice)
            voiced = True
            heard = s.hear(sound, seconds, language, "audio/mpeg", keyterms=KEYTERMS)["text"]
            lost = amounts(meaning) - set(heard_numbers(heard))
            again = None
            if lost:
                seconds /= 2  # what this one costs, and what is printed if it is not saved
                again = s.hear(ending(sound), seconds, language, "audio/mpeg", keyterms=KEYTERMS)["text"]
                heard, lost = f"{heard}\n  its ending again: {again}", lost - set(heard_numbers(again))
        except NotRecorded:
            cost = (0 if voiced else len(text) / 1000 * PRICE["tts_1k"]) + seconds / 60 * PRICE["stt_min"]
            missing += cost
            print(f"{'NOT LISTENED TO' if voiced else 'NOT SAVED'} {cost:.2f}  {voice}\n  {text}\n  {meaning}")
            continue
        wrong += [text] if lost else []
        print(f"{'WRONG, no ' + str(lost) if lost else 'ok, on a second listen' if again else 'ok'}  {voice}\n  {text}\n  heard: {heard}")
    print(f"\n{missing:.2f} credits still to buy. {s.spent() - before:.2f} spent now, {s.spent():.2f} in the ledger.")
    return 1 if wrong or missing else 0


if __name__ == "__main__":
    sys.exit(run())
