"""The web server: routes, limits and headers. Every change returns the whole page state, so the page never merges anything."""
import functools
import hashlib
import ipaddress
import logging
import os
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from api import store
from api.call import LINES, RUPEES, Call, NotNow
from api.models import (
    TURN_ID,
    Answer,
    Ask,
    Change,
    Decision,
    Go,
    Household,
    LetterAsk,
    LetterLanguage,
    Start,
    Text,
    WhatIf,
    Written,
)
from api.store import AI_TURNS, SOUNDS, Store, TooMany
from engine.planner import QUESTIONS
from sarvam.client import NotRecorded, Sarvam
from sarvam.intake import BadImage, NoLoan, check_image, from_notice, from_voice
from sarvam.letter import available_languages, draft_letter, letters_for
from sarvam.understand import FEE_OF, answers, doing, plain_fact, understand, yes_or_no
from sarvam.wording import rupees, spoken

log = logging.getLogger("midas")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
sarvam, sessions = Sarvam(), Store()
saved = Sarvam(mode="replay")  # never calls Sarvam

# The voice belongs to the speaker, not the language. First choices: Aakash still has to pick by ear.
TO_LENDER, TO_MEENA, EXAMPLE = "shubh_enhi_banking", "gokul_ta_narration", "aparna_hi_customer"
VOICES = {  # what Midas sounds like in each language
    "hi-IN": TO_LENDER, "ta-IN": TO_MEENA, "en-IN": "shubh_en_narration", "te-IN": "tarun_te_narration", "kn-IN": "chetan_kn_conversation",
    "ml-IN": "sreejith_ml_customer", "mr-IN": "soham_mr_narration", "bn-IN": "arnab_bn_conversation", "gu-IN": "bhavik_gu_conversation",
    "pa-IN": "anand_pa_conversation", "od-IN": "ashis_or_customer"}
SAMPLE_NOTICE = Path(__file__).parent.parent / "data/sample_notice.png"
MAX_BODY = 2_200_000
CLIP_STARTS = {"audio/webm": (0, b"\x1aE\xdf\xa3"), "audio/mp4": (4, b"ftyp")}  # what each kind of recording begins with
LEAST_CLIP = 1_000  # bytes. Under half a second of speech
CLIP_SECONDS = 29  # every clip is charged as the longest one allowed: its size says little about its length, and the browser cannot be trusted
# ponytail: about five times too much for a short answer. Read the length out of the file if the credit limit starts stopping people
SPOKEN = "hi-IN", "ta-IN", "en-IN"  # what people answer in, with the sample family
WAIT = 7  # seconds for hearing and understanding one spoken turn. The page gives up at 8 and opens the answer buttons
helpers = ThreadPoolExecutor(40)  # work that ran out of time finishes here, unused, so its credits are still written down
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; object-src 'none'; base-uri 'none'; "
                               "form-action 'self'; frame-ancestors 'none'",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
    "Referrer-Policy": "no-referrer",
    "Strict-Transport-Security": "max-age=31536000",
    "X-Content-Type-Options": "nosniff"}

letter_languages = functools.cache(available_languages)  # 72 files to read, and they never change while the server runs
sounds, sounds_lock = OrderedDict(), threading.Lock()  # hash -> (text, language, voice, lock): with EXAMPLES, all /audio will say
EXAMPLES = {f"{group}-{i}": (spoken(x["say"], x["language"]), x["language"], EXAMPLE, threading.Lock())  # "demo-0": Dock.tsx uses these names
            for group, lines in LINES.items() for i, x in enumerate(lines)}

EXAMPLE_WORDS = {x["say"] for lines in LINES.values() for x in lines}


@app.middleware("http")
async def guard(request: Request, call_next):
    size = request.headers.get("content-length", "")
    if request.method in ("POST", "PUT") and (not size.isdigit() or "transfer-encoding" in request.headers):
        r = JSONResponse({"detail": "Content-Length is needed"}, 411)
    elif size.isdigit() and int(size) > MAX_BODY:
        r = JSONResponse({"detail": "too large"}, 413)
    else:
        r = await call_next(request)
    r.headers.update(HEADERS)
    if request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-store"
    elif not request.url.path.startswith(("/audio/", "/assets/")):
        r.headers["Cache-Control"] = "no-cache"  # these keep their names, so a browser must ask whether its copy is still the newest
    return r


# ---- the page state ---------------------------------------------------------
def audio_url(s, line):
    voice, text = VOICES[line["language"]], spoken(line["text"], line["language"])
    key = hashlib.sha256(f"{voice}|{text}".encode()).hexdigest()[:24]
    if key not in s.sounds and len(s.sounds) >= SOUNDS:
        return None
    s.sounds.add(key)
    with sounds_lock:
        sounds.setdefault(key, (text, line["language"], voice, threading.Lock()))
        sounds.move_to_end(key)
        if len(sounds) > 5_000:
            sounds.popitem(last=False)
    return f"/audio/{key}.mp3"


def voice_state(s):
    return "off" if not sarvam.can_hear() else "ready" if s.clips < store.CLIPS else "used_up"


def page(s):
    v = s.call.view()
    v["say"] = [line | {"audio": audio_url(s, line)} for line in v["say"]]
    return v | {"id": s.id, "mode": sarvam.mode, "voice": voice_state(s), "letters": letters_for(s.call),
                "letter_languages": letter_languages(sarvam),
                "notices_left": max(0, store.NOTICES - s.notices),
                "credits_left": max(0, round(sarvam.limit - sarvam.spent(), 1))}


def find(sid):
    s = sessions.get(sid)
    if s is None:
        raise HTTPException(404, "this call has ended")
    return s


def change(sid, body, move):
    """Run one move. A repeated click gets the earlier page; a click on an old page gets 409 and the current one."""
    s = find(sid)
    with s.lock:
        if body.turn_id in s.pages:
            return s.pages[body.turn_id]
        try:
            if body.step != s.call.step:
                raise NotNow("the page was out of date")
            move(s)
        except NotNow as e:
            return JSONResponse({"detail": str(e), "page": page(s)}, 409)
        now = page(s)
        s.remember(body.turn_id, now)
        return now


def read_reply(phase, topic, text, languages=()):
    """(facts, agreed, kind). If the words are no answer, kind says what the person is doing instead: asking who is calling, for example.

    An example answer, word for word, is read from Sarvam's saved answer, so the demo goes the same way every time. Live, Sarvam
    once gave half of lender B's. Everything else, and an example given to a question it was not written for, goes to Sarvam."""
    if text in EXAMPLE_WORDS:
        try:
            return *understand(saved, topic, text), None
        except NotRecorded:
            pass
    facts, agreed = understand(sarvam, topic, text, languages) if phase in ("lender", "readback") else ([], False)
    settled = agreed and answers(facts)
    if settled and (topic, "unclear") not in [(f["topic"], f["answer"]) for f in facts]:
        return facts, True, None
    try:
        kind = doing(sarvam, phase, topic, text)
        return facts, agreed, kind if not settled or kind == "pay" else None  # "transfer 5000 and it is done" is not a fee
    except Exception as e:  # noqa: BLE001 - Midas then does what it can with the facts alone
        log.warning("reply not sorted: %s", type(e).__name__)
        return facts, agreed, None


def obey(call, yes, text, typed):
    """A plain yes or no, to whatever the call is waiting for."""
    if call.phase == "readback":
        return call.readback(yes, text, typed)
    if call.phase == "accept":
        return call.decide(call.waiting[0]["id"], accept=yes, text=text, typed=typed)
    call.go(yes, text, typed)


def languages(call):
    """(what an answer may be in, what to ask Sarvam for when it guesses something else)"""
    if not call.own:
        return SPOKEN, next((x["language"] for x in reversed(call.log) if x["who"] == "midas"), "hi-IN")
    theirs = call.ask_in.get(call.loan, "hi-IN")  # the visitor repeats the lender's answer, or holds out the phone
    return (call.language, theirs, "hi-IN", "en-IN"), theirs if call.language == "en-IN" else call.language


def listen(s, text, typed, end=None):
    """One turn of words, from whoever the call is waiting for. Understanding them stops at `end`, if there is one."""
    call = s.call
    if call.phase == "done":
        raise NotNow("the call is over")
    said = None if call.phase == "lender" else yes_or_no(text, call._reading()["amount"] if call.phase == "readback" else None)
    if said is not None and not (call.phase == "accept" and call.waiting[0]["amount"] is None and said):
        return obey(call, said, text, typed)
    if call.phase in ("lender", "readback") and (plain := plain_fact(call.topic, text)):
        return call.lender_says(text, [plain], typed)
    if call.phase != "start" and not (call.phase == "accept" and call.waiting[0]["amount"] is None) and s.ai_turns < AI_TURNS:
        s.ai_turns += 1
        try:
            facts, agreed, kind = helpers.submit(read_reply, call.phase, call.topic, text, languages(call)[0]).result(end and max(0, end - time.monotonic()))
        except Exception as e:  # noqa: BLE001 - whatever went wrong at Sarvam, a person can press the answer
            log.warning("reply not understood: %s", type(e).__name__)
            agreed = kind = None
        if kind == "no" and call.phase != "lender" or kind == "yes" and call.phase == "pause":
            return obey(call, kind == "yes", text, typed)
        if kind == "dont_know" and call.topic in QUESTIONS:
            return call.lender_says(text, [{"topic": call.topic, "answer": "needs_approval", "amount": None, "quote": text}], typed)
        if kind:  # a yes to a question or an amount that only Prism heard is never used: Midas asks for a plain one
            return call.aside(("sure" if call.topic in QUESTIONS or call.phase != "lender" else "number") if kind in ("yes", "no") else kind, text, typed)
        if agreed:
            return call.lender_says(text, facts, typed)
    call.stuck(text, typed)


def hear(s, audio, mime):
    """One recorded turn. Its words then go exactly the way typed ones do."""
    if s.call.phase == "done" or s.clips >= store.CLIPS:
        raise NotNow("no more recordings can be heard now")
    s.clips += 1
    end = time.monotonic() + WAIT
    try:
        heard = helpers.submit(sarvam.hear, audio, CLIP_SECONDS, mime=mime).result(WAIT)
        expected, asked = languages(s.call)
        if heard["language"] not in (None, *expected):  # a wrong guess, and its words are noise
            heard = helpers.submit(sarvam.hear, audio, CLIP_SECONDS, asked, mime=mime).result(max(0, end - time.monotonic()))
        text = heard["text"].strip()
    except Exception as e:  # noqa: BLE001 - whatever went wrong at Sarvam, a person can type or press the answer
        log.warning("speech not heard: %s", type(e).__name__)
        return s.call.stuck("", typed=False)
    if not any(c.isalnum() for c in text):
        return s.call.silent()
    listen(s, text, typed=False, end=end)


async def recording(request: Request):
    """The clip is the whole body, so nothing has to take a form apart. Returns (bytes, type)."""
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    audio = await request.body()
    if len(audio) < LEAST_CLIP:
        raise HTTPException(400, "that recording is too short")
    at, start = CLIP_STARTS.get(mime, (0, None))
    if start is None or audio[at:at + len(start)] != start:
        raise HTTPException(415, "that is not a recording Midas can use")
    return audio, mime


def visitor(request):
    """Whose hourly count a new call goes on. Render sits behind Cloudflare, which overwrites this header; anywhere else a visitor could fake it."""
    here = request.client.host if request.client else "?"
    if not os.getenv("RENDER"):  # Render sets this itself
        return here
    try:
        ip = ipaddress.ip_address(request.headers.get("cf-connecting-ip", ""))
    except ValueError:
        log.warning("no visitor address from the proxy: everyone may share one hourly count")
        return here
    return str(ip if ip.version == 4 else ipaddress.ip_network((ip, 64), strict=False))


# ---- routes -----------------------------------------------------------------
@app.post("/api/sessions")
def start(body: Start, request: Request):
    try:
        s = sessions.create(body.start, visitor(request))
    except TooMany:
        raise HTTPException(429, "too many calls from here in the last hour") from None
    if kept := body.saved:
        s.call.restore(kept.for_engine(), kept.cash, kept.languages(), [(x.loan, x.topic, x.label, x.condition) for x in kept.answers],
                       [(x.loan, x.topic, x.amount) for x in kept.numbers], [(x.what, x.loan) for x in kept.written], kept.assumed(),
                       language=kept.language)
    return page(s)


@app.get("/api/sessions/{sid}")
def look(sid: str):
    s = find(sid)
    with s.lock:
        return page(s)


@app.post("/api/sessions/{sid}/text")
def text(sid: str, body: Text):
    return change(sid, body, lambda s: listen(s, body.text, typed=True))


@app.post("/api/sessions/{sid}/turn")
def turn(sid: str, turn_id: Annotated[str, Query(pattern=TURN_ID)], step: Annotated[int, Query(ge=0)],
         clip: Annotated[tuple, Depends(recording)]):
    """One recorded turn, spoken by whoever the call is waiting for."""
    return change(sid, Change(turn_id=turn_id, step=step), lambda s: hear(s, *clip))


@app.post("/api/sessions/{sid}/answer")
def answer(sid: str, body: Answer):
    """The answer buttons and the amount box beside them."""
    def move(s):
        topic, facts = s.call.topic, []
        number = FEE_OF.get(topic) if topic in QUESTIONS else topic
        condition = body.condition if body.answer == "yes_if" else None
        label = "yes, with a condition" if body.answer == "yes_if" else (body.answer or "").replace("_", " ")
        amount = "" if body.amount is None else rupees(body.amount) if number in RUPEES else f"{body.amount} day{'' if body.amount == 1 else 's'}"
        words = ", ".join(filter(None, [f"{label}: {condition}" if condition else label, amount]))
        if topic in QUESTIONS and body.answer:
            facts.append({"topic": topic, "answer": body.answer, "amount": None, "quote": words, "condition": condition})
        if number and body.amount is not None:
            facts.append({"topic": number, "answer": "info", "amount": body.amount, "quote": words})
        s.call.lender_says(words, facts, typed=True, pressed=True)
    return change(sid, body, move)


@app.post("/api/sessions/{sid}/facts/{fact_id}")
def decide(sid: str, fact_id: str, body: Decision):
    return change(sid, body, lambda s: s.call.decide(fact_id, body.accept, body.amount))


@app.post("/api/sessions/{sid}/go")
def go(sid: str, body: Go):
    return change(sid, body, lambda s: s.call.go(body.yes))


@app.post("/api/sessions/{sid}/ask")
def ask(sid: str, body: Ask):
    """Someone's own lender can answer now. Which question it was, they choose from what is still open."""
    return change(sid, body, lambda s: s.call.ask(body.loan, body.topic))


@app.post("/api/sessions/{sid}/written")
def written(sid: str, body: Written):
    return change(sid, body, lambda s: s.call.confirm_written(
        body.loan, body.what, amount=body.amount, days=body.days, value=body.value,
        names_jewel=body.names_jewel, condition_met=body.condition_met, refused=body.refused))


@app.post("/api/sessions/{sid}/what-if")
def what_if(sid: str, body: WhatIf):
    """What a no to one yes would change. A preview: the call stays as it is."""
    s = find(sid)
    with s.lock:
        try:
            return s.call.what_if(body.loan, body.topic)
        except NotNow as e:
            raise HTTPException(409, str(e)) from None


@app.post("/api/sessions/{sid}/undo")
def undo(sid: str, body: Change):
    return change(sid, body, lambda s: s.call.undo())


@app.post("/api/sessions/{sid}/restart")
def restart(sid: str, body: Change):
    return change(sid, body, lambda s: s.call.restart())


@app.put("/api/sessions/{sid}/household")
def household(sid: str, body: Household):
    return change(sid, body, lambda s: s.call.household(body.for_engine(), body.cash, body.own, body.languages(), body.assumed(), body.language))


@app.post("/api/sessions/{sid}/letter")
def letter(sid: str, body: LetterAsk):
    """Build a written confirmation letter draft for one lender from fixed paragraphs."""
    s = find(sid)
    with s.lock:
        if s.call.phase != "done":
            raise HTTPException(409, "finish the calls before drafting letters")
        if not any(item["loan"] == body.loan for item in letters_for(s.call)):
            raise HTTPException(404, "no letter is needed for that lender")
        return draft_letter(sarvam, s.call.rescue, body.loan, body.language, s.call.conditions)


@app.get("/api/sample-letter")
@functools.cache
def sample_letter(language: LetterLanguage = "ta-IN"):
    """The demo family's letter to lender A, for the opening page. Nobody's call is needed, and it reads saved words only."""
    call = Call("judge")
    return draft_letter(saved, call.rescue, "A", language, call.conditions)


@app.get("/api/sample-notice.png")
def sample_notice_image():
    return FileResponse(SAMPLE_NOTICE, media_type="image/png")


@app.post("/api/sessions/{sid}/notice/sample")
def sample_notice(sid: str):
    """Read the built-in made-up notice. Changes nothing until the visitor submits the form."""
    find(sid)
    try:
        return from_notice(sarvam, SAMPLE_NOTICE.read_bytes(), "image/png")
    except Exception as e:  # noqa: BLE001 - the visitor can type the numbers instead
        log.warning("sample notice not read: %s", type(e).__name__)
        raise HTTPException(503, "Midas could not read the sample notice. Type the figures instead.") from None


async def whole_body(request: Request):
    return await request.body()


@app.post("/api/sessions/{sid}/notice")
def upload_notice(sid: str, request: Request, data: Annotated[bytes, Depends(whole_body)], made_up: Annotated[bool, Query()] = False):
    """Read one uploaded made-up notice image. Changes nothing until the visitor submits the form.

    Not async: Document AI can take a minute, and everyone else would wait for it."""
    s = find(sid)
    if not made_up:
        raise HTTPException(400, "confirm first that this is a made-up notice")
    mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
    try:
        check_image(data, mime)
    except BadImage as e:
        raise HTTPException(415, str(e)) from None
    with s.lock:
        if s.notices >= store.NOTICES:
            raise HTTPException(429, "only two notices can be read in one rescue")
        s.notices += 1
        left = max(0, store.NOTICES - s.notices)
    try:
        fields = from_notice(sarvam, data, mime)
    except Exception as e:  # noqa: BLE001 - the visitor can type the numbers instead
        log.warning("uploaded notice not read: %s", type(e).__name__)
        raise HTTPException(503, "Midas could not read that notice. Type the figures instead.") from None
    return fields | {"notices_left": left}


@app.post("/api/sessions/{sid}/loan/spoken")
def spoken_loan(sid: str, clip: Annotated[tuple, Depends(recording)]):
    """One loan described aloud. Changes nothing until the visitor submits the form."""
    s = find(sid)
    with s.lock:
        if s.clips >= store.CLIPS:
            raise HTTPException(429, "no more recordings can be heard in this rescue")
        s.clips += 1
    audio, mime = clip
    try:
        fields = from_voice(sarvam, audio, CLIP_SECONDS, mime)
    except NoLoan:
        raise HTTPException(422, "no loan details in that recording") from None
    except Exception as e:  # noqa: BLE001 - the visitor can type the numbers instead
        log.warning("spoken loan not read: %s", type(e).__name__)
        raise HTTPException(503, "Midas could not use that recording. Type the figures instead.") from None
    return fields | {"voice": voice_state(s)}


@app.get("/audio/{key}.mp3")
def audio(key: str):
    """Speech is made when the browser first asks for it, so the plan never waits for a voice."""
    if (known := EXAMPLES.get(key) or sounds.get(key)) is None:
        raise HTTPException(404, "Midas has not said this")
    line, language, voice, lock = known
    try:
        with lock:  # the same sentence is bought once
            sound = sarvam.say(line, language, voice)
    except Exception as e:  # noqa: BLE001 - the page shows the words and carries on
        log.warning("no sound: %s", type(e).__name__)
        raise HTTPException(503, "no sound; read the text") from None
    return Response(sound, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})


@app.get("/api/health")
def health():
    return {"ok": True, "mode": sarvam.mode, "credits": sarvam.spent() < sarvam.limit}


if (dist := Path(__file__).parent.parent / "web/dist").is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
