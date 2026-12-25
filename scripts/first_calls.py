"""One small real call to every Sarvam product Midas uses. Prints the answer, credits and milliseconds.

SARVAM_MODE=record uv run --env-file .env python -m scripts.first_calls
Answers are saved, so a second run costs nothing. Your clips go in recordings/voices/ as 11.m4a, 12.m4a and so on.
Speech to listen to lands in recordings/voices/listen/, which is never committed.
"""
import json
import sys
from pathlib import Path

from sarvam.client import MIMES, Sarvam

VOICES = Path("recordings/voices")
LINES = {row["id"]: row for row in json.loads(Path("data/lender_lines.json").read_text(encoding="utf-8"))}
SAID = "Haan, lekin manager se poochna hoga. Fee four ninety-nine rupees."
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["answer", "amount"], "properties": {
    "answer": {"type": "string", "enum": ["yes", "needs_approval", "no"]}, "amount": {"type": "integer"}}}
CHOICES = {"yes": "clear agreement", "yes_if": "agreement with a condition",
           "needs_approval": "they must ask a manager or check first", "no": "clear refusal", "unclear": "cannot tell"}
NOTICE = {"type": "object", "properties": {
    "lender": {"type": "string", "description": "Name of the lender"},
    "owed": {"type": "integer", "description": "Amount owed today, in rupees"},
    "demand": {"type": "integer", "description": "Amount to be paid now, in rupees"},
    "deadline_days": {"type": "integer", "description": "Working days allowed to pay"},
    "limit": {"type": "integer", "description": "Loan-to-value limit, in percent"}}}
MEENA = "அம்... என் செயின அடகு வெச்சிருக்கேன். கடன் ஐம்பதாயிரம், இல்ல இல்ல, அறுபதாயிரம் ரூபாய்."


def listen(s, name, *say):
    folder = VOICES / "listen"
    folder.mkdir(parents=True, exist_ok=True)
    audio = s.say(*say)
    (folder / f"{name}.mp3").write_bytes(audio)
    return audio


def prism(s, said):
    asked = "Will you let one jewel out while the loan stays open?"  # without the question a clear yes scores 0.13
    return s.decide({"question": asked, "answer": said}, {"frees": {
        "type": "choice", "instructions": "What did the lender answer to the question?", "criteria": CHOICES}})["frees"]


def jobs(s):
    yield "105B, strict JSON with enum", lambda: s.chat([
        {"role": "system", "content": "Did the lender agree to release a jewel? amount = the fee in rupees, or -1."},
        {"role": "user", "content": SAID}], SCHEMA)
    yield "105B Conversations", lambda: s.chat([
        {"role": "system", "content": "Write ONE short question in simple spoken Hindi mixed with English, in Roman letters."},
        {"role": "user", "content": "Ask a gold loan lender for the fee to release one bangle."}],
        model="sarvam-105b-conversations", max_tokens=120)
    yield "Prism, a maybe", lambda: prism(s, SAID)
    yield "Prism, a clear yes", lambda: prism(s, LINES[12]["say"])
    for voice in ("gokul_ta_narration", "vijay_ta_narration"):
        yield f"Bulbul Tamil, {voice}, digits", lambda v=voice: len(
            listen(s, f"{v}-digits", "இப்போ மொத்தம் ₹20,400 போதும்.", "ta-IN", v))
        yield f"Bulbul Tamil, {voice}, words", lambda v=voice: len(
            listen(s, f"{v}-words", "இப்போ மொத்தம் இருபதாயிரத்து நானூறு ரூபாய் போதும்.", "ta-IN", v))
    for voice in ("shubh_enhi_banking", "aparna_hi_customer"):
        yield f"Bulbul for lenders, {voice}", lambda v=voice: len(listen(
            s, v, "Twenty thousand four hundred. Two, zero, four, zero, zero. Sahi hai?", "hi-IN", v, 0.95))
    yield "Translate", lambda: s.translate("Please confirm in writing that the release fee is ₹499 and the loan balance is ₹20,400.")
    yield "Dictate, on Bulbul's own voice", lambda: s.dictate(
        s.say(MEENA, "ta-IN", "gokul_ta_narration"), 15, "audio/mpeg",
        'Return JSON only: {"jewel": string or null, "owed": rupees or null}. Use only what the speaker finally said.')
    yield "Document AI", lambda: s.read_notice(
        Path("data/sample_notice.png").read_bytes(), "notice.png", "image/png", NOTICE)
    kinds = {end: mime for mime, end in MIMES.items()}
    for path in sorted(p for p in VOICES.glob("*.*") if p.suffix[1:] in kinds):
        for mode in ("codemix", "transcribe"):
            # 20 seconds is a guess on the high side; Sarvam bills the real length
            yield f"Saaras {mode}, {path.name}", lambda p=path, m=mode: s.hear(
                p.read_bytes(), 20, mime=kinds[p.suffix[1:]], mode=m)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    s = Sarvam()
    print(f"mode {s.mode}, spent {s.spent():.2f}, limit {s.limit:.0f}")
    for name, job in jobs(s):
        before = s.spent()
        try:
            answer = json.dumps(job(), ensure_ascii=False)
        except Exception as e:  # noqa: BLE001 - one product failing must not hide the others
            answer = f"FAILED {type(e).__name__}: {str(e)[:400]}"
        spent = s.spent() - before
        ms = json.loads(s.book.read_text(encoding="utf-8").splitlines()[-1])["ms"] if spent else "saved"
        print(f"\n{name}  [{spent:.4f} credits, {ms} ms]\n  {answer}")
    print(f"\nTotal in the ledger: {s.spent():.2f} credits")


if __name__ == "__main__":
    main()
