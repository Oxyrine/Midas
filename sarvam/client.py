"""The only file allowed to call Sarvam. It saves every answer and stops at a credit limit.

Offline self-test (no key, no credits):  uv run python -m sarvam.client
Real use:  pip install -U "sarvamai>=0.1.52"  then set SARVAM_API_KEY and SARVAM_MODE=live

SARVAM_MODE=replay  use saved answers only; a missing one raises NotRecorded (the default, and for tests)
SARVAM_MODE=record  use a saved answer if there is one, otherwise call Sarvam once and save it
SARVAM_MODE=live    call Sarvam for speech and chat; spoken audio still comes from the cache.
                    If the call fails, a saved answer to the same request is used instead

Every call was run against Sarvam on 25 Dec 2026, except browser WebM. Results: docs/first-calls.md
"""
import base64
import hashlib
import json
import os
import threading
import time
from pathlib import Path

import httpx

PRICE = {"stt_min": 0.49, "tts_1k": 2.0, "in_1m": 10.0, "out_1m": 25.0, "translate_1k": 2.0, "page": 1.0,
         "prism_1m": 4.0, "dictate_min": 0.5}
# Not sent with a visitor's voice: Saaras writes these where nobody said them (docs/evaluation.md). Kept for answers saved with them
KEYTERMS = ["part-release", "bangle", "necklace", "chain", "gold loan", "loan close", "scheme",
            "manager", "valuation", "charges"]


FAST = {"timeout_in_seconds": 8, "max_retries": 0}    # a person is waiting; the SDK would retry twice
QUICK = {"timeout_in_seconds": 3, "max_retries": 0}   # a second opinion is not worth a long wait
SLOW = {"timeout_in_seconds": 20, "max_retries": 1}


class BadAnswer(ValueError):
    """The model replied, and was paid, but the reply is unusable: broken JSON, or text it did not translate."""


class NotRecorded(RuntimeError):
    pass


class OutOfCredits(RuntimeError):
    pass


MIMES = {"audio/webm": "webm", "audio/mp4": "m4a", "audio/wav": "wav", "audio/mpeg": "mp3", "audio/ogg": "ogg"}


def clip(audio, seconds, mime):
    if not 0.3 <= seconds <= 29:
        raise ValueError("clip must be 0.3 to 29 seconds")
    return "clip." + MIMES[mime], audio, mime


class NoticeUnread(RuntimeError):
    """Document AI took the page but gave no result."""


def maybe_billed(e):
    """False only if Sarvam surely did no work: it was never reached, or it refused the request."""
    status = getattr(e, "status_code", None)
    if status is not None:
        return not 400 <= status < 500
    if isinstance(e, (httpx.ConnectError, httpx.ConnectTimeout)):
        return False
    return isinstance(e, (httpx.TransportError, NoticeUnread))


class Sarvam:
    def __init__(self, folder="recordings", mode=None, limit=None, sdk=None):
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.mode = mode or os.getenv("SARVAM_MODE", "replay")
        self.limit = float(limit if limit is not None else os.getenv("CREDIT_LIMIT", "50"))
        self.book, self.lock, self._sdk = self.dir / "ledger.jsonl", threading.Lock(), sdk
        self.held = 0.0  # credits promised to calls still running

    def can_hear(self):
        """Whether a new clip could be turned into text now. Speech is never answered from saved files."""
        return self.mode != "replay" and bool(self._sdk or os.getenv("SARVAM_API_KEY")) and self.spent() < self.limit

    # ---- money ------------------------------------------------------------
    def spent(self):
        if not self.book.exists():
            return 0.0
        return round(sum(json.loads(line)["credits"] for line in self.book.read_text(encoding="utf-8").splitlines()), 4)

    def _call(self, kind, request, estimate, run, price, always_cache=False, check=None):
        """run() -> JSON-safe answer. price(answer) -> actual credits. Estimates are checked first.

        check(answer) runs after the spending is written down and before anything is saved."""
        key = hashlib.sha256(json.dumps([kind, request], sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]
        saved = self.dir / f"{kind}-{key}.json"
        if saved.exists() and (self.mode != "live" or always_cache):
            return json.loads(saved.read_text(encoding="utf-8"))
        if self.mode == "replay":
            raise NotRecorded(f"{kind} answer not saved: {saved.name}")
        with self.lock:
            if self.spent() + self.held + estimate > self.limit:
                raise OutOfCredits(f"{self.spent():.2f} spent, limit {self.limit:.2f}")
            self.held += estimate
        start = time.time()

        def note(credits, **more):
            line = {"at": int(start), "kind": kind, "credits": round(credits, 5),
                    "ms": int((time.time() - start) * 1000), **more}
            with self.lock, self.book.open("a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
        try:
            try:
                answer = run()
            except Exception as e:
                if maybe_billed(e):  # count the estimate, so the limit can only be too careful
                    note(estimate, failed=type(e).__name__)
                raise
            asked = isinstance(answer, dict) and answer.get("request_id")
            note(price(answer), **({"request_id": asked} if asked else {}))  # Sarvam's own name for the call
            if check:
                check(answer)
        except Exception:
            if self.mode == "live" and saved.exists():
                return json.loads(saved.read_text(encoding="utf-8"))
            raise
        finally:
            with self.lock:
                self.held -= estimate
        if self.mode == "record" or always_cache:
            saved.write_text(json.dumps(answer, ensure_ascii=False), encoding="utf-8")
        return answer

    @property
    def sdk(self):
        if self._sdk is None:
            from sarvamai import SarvamAI
            self._sdk = SarvamAI(api_subscription_key=os.environ["SARVAM_API_KEY"])
        return self._sdk

    # ---- the products --------------------------------------------------
    def hear(self, audio, seconds, language=None, mime="audio/webm", mode="codemix", keyterms=()):
        """Saaras v4. One clip, 30 seconds at most. language=None lets Sarvam detect it. keyterms: words it should listen for, and will also invent."""
        file = clip(audio, seconds, mime)
        extra = ({"language_code": language} if language else {}) | ({"keyterms": keyterms} if keyterms else {})

        def run():
            r = self.sdk.speech_to_text.transcribe(file=file, model="saaras:v4", mode=mode,
                                                   request_options=FAST, **extra)
            return {"text": r.transcript, "language": r.language_code, "request_id": getattr(r, "request_id", None)}
        cost = seconds / 60 * PRICE["stt_min"]
        return self._call("stt", [hashlib.sha256(audio).hexdigest(), language, mode, list(keyterms)], cost, run, lambda _: cost)

    def chat(self, messages, schema=None, model="sarvam-105b", max_tokens=400, cache=False, quick=False):
        """Sarvam 105B, through Token Factory (/v2). With a schema the answer is a dict; check it again with Pydantic."""
        extra = {"response_format": {"type": "json_schema", "json_schema": {
            "name": "answer", "strict": True, "schema": schema}}} if schema else {}
        if model == "sarvam-105b":
            extra["reasoning_effort"] = None  # reasoning tokens cost credits and time

        def run():
            r = self.sdk.chat.completions_v2(model=model, messages=messages, temperature=0, max_tokens=max_tokens,
                                             request_options=QUICK if quick else FAST, **extra)
            text = r.choices[0].message.content or ""
            if schema and text.rstrip().endswith("]"):  # 105B can finish a list, then send only blanks to the token limit
                text = text.rstrip() + "}"
            return {"answer": text,
                    "in": r.usage.prompt_tokens, "out": r.usage.completion_tokens}

        def check(a):
            if schema:
                try:
                    json.loads(a["answer"])
                except ValueError as e:
                    raise BadAnswer(a["answer"][:200]) from e
        size = len(json.dumps(messages, ensure_ascii=False).encode())
        cost = lambda i, o: i / 1e6 * PRICE["in_1m"] + o / 1e6 * PRICE["out_1m"]
        text = self._call("chat", [model, messages, schema, max_tokens], cost(size, max_tokens), run,
                          lambda a: cost(a["in"], a["out"]), cache, check)["answer"]
        return json.loads(text) if schema else text

    def decide(self, state, questions):
        """Sarvam Prism. Returns {question id: {"choice", "confidence", "probabilities"}}."""
        def run():
            r = self.sdk.decisions.create(model="sarvam-prism", state=state, questions=questions, request_options=QUICK)
            return {"answers": {k: {"choice": a.choice, "confidence": a.confidence, "probabilities": a.probabilities}
                                for k, a in r.answers.items()}, "in": r.usage.input_tokens}
        size = len(json.dumps([state, questions], ensure_ascii=False).encode())
        return self._call("prism", [state, questions], size / 1e6 * PRICE["prism_1m"], run,
                          lambda a: a["in"] / 1e6 * PRICE["prism_1m"])["answers"]

    def dictate(self, audio, seconds, mime="audio/webm", output_rules=None):
        """Dictate. "transcript" is what was heard; "text" is tidied; "output" follows output_rules."""
        file = clip(audio, seconds, mime)
        extra = {"output_rules": output_rules} if output_rules else {}

        def run():
            r = self.sdk.dictate.transcribe(file=file, request_options=SLOW, **extra)
            return {"transcript": r.transcript, "text": r.text, "output": r.output.text if r.output else None,
                    "degraded": bool(getattr(r, "degraded", None))}  # then "text" is only the raw transcript
        cost = seconds / 60 * PRICE["dictate_min"]
        return self._call("dictate", [hashlib.sha256(audio).hexdigest(), output_rules], cost, run, lambda _: cost)

    def say(self, text, language, speaker, pace=1.0):
        """Bulbul v4 Flash. Returns MP3 bytes. The same sentence is never paid for twice."""
        if len(text) > 600:
            raise ValueError("split long speech; it is the most expensive part of Midas")

        def run():
            r = self.sdk.text_to_speech.convert(text=text, language_code=language, model="bulbul:v4-flash",
                                                speaker=speaker, pace=pace, speech_sample_rate=24000,
                                                output_audio_codec="mp3", request_options=SLOW)
            return {"mp3": "".join(r.audios)}
        cost = len(text) / 1000 * PRICE["tts_1k"]
        return base64.b64decode(self._call("tts", [text, language, speaker, pace], cost, run, lambda _: cost, True)["mp3"])

    def translate(self, text, source="en-IN", target="ta-IN"):
        """Sarvam Translate, for letters. 2,000 characters at most."""
        if len(text) > 2000:
            raise ValueError("split the letter")

        def run():
            return {"text": self.sdk.text.translate(input=text, source_language_code=source,
                                                    target_language_code=target,
                                                    model="sarvam-translate:v1",
                                                    request_options=SLOW).translated_text}
        def check(a):
            if a["text"].strip() == text.strip():  # a colon in the English made the Tamil model do this
                raise BadAnswer("came back untranslated")
        cost = len(text) / 1000 * PRICE["translate_1k"]
        return self._call("translate", [text, source, target], cost, run, lambda _: cost, True, check)["text"]

    def read_notice(self, data, name, mime, schema, language="en-IN", wait=60):
        """Document AI Extract. One page. Made-up papers only: Sarvam keeps files for 45 days."""
        def run():
            job = self.sdk.doc_ai.extract(file=[(name, data, mime)], schema=json.dumps(schema), language=language)
            try:  # the page is paid for from here on, whatever goes wrong
                end = time.time() + wait
                while time.time() < end:
                    state = self.sdk.doc_ai.get_status(job_id=job.job_id).status
                    if state in ("completed", "partially_completed"):
                        r = self.sdk.doc_ai.get_results(job_id=job.job_id)
                        return json.loads(json.dumps({"fields": r.result, "notes": r.annotations}, default=lambda o: o.dict()))
                    if state in ("failed", "rejected"):
                        break
                    time.sleep(5)
            except Exception as e:
                raise NoticeUnread("notice could not be read; use the typed form") from e
            raise NoticeUnread("notice could not be read; use the typed form")
        return self._call("extract", [hashlib.sha256(data).hexdigest(), schema, language], PRICE["page"], run,
                          lambda _: PRICE["page"], True)


def tests():
    import tempfile
    from types import SimpleNamespace as N
    calls = []

    def convert(**k):
        calls.append(k["text"])
        return N(audios=[base64.b64encode(b"mp3").decode()])

    def completions(**k):
        calls.append("chat")
        return N(choices=[N(message=N(content='{"facts": []}'))], usage=N(prompt_tokens=1000, completion_tokens=100))
    sdk = N(text_to_speech=N(convert=convert), chat=N(completions_v2=completions),
            speech_to_text=N(transcribe=lambda **k: N(transcript="haan", language_code="hi-IN")))
    with tempfile.TemporaryDirectory() as d:
        s = Sarvam(d, "record", 1, sdk)
        assert s.say("வணக்கம்", "ta-IN", "x") == b"mp3" == s.say("வணக்கம்", "ta-IN", "x") and len(calls) == 1
        msg = [{"role": "user", "content": "hi"}]
        assert s.chat(msg, {"type": "object"}) == {"facts": []} == s.chat(msg, {"type": "object"}) and len(calls) == 2
        assert s.hear(b"abc", 6)["text"] == "haan"
        assert abs(s.spent() - (7 * .002 + .01 + .0025 + .049)) < 1e-3, s.spent()
        off = Sarvam(d, "replay", 0, None)
        assert off.say("வணக்கம்", "ta-IN", "x") == b"mp3" and off.chat(msg, {"type": "object"}) == {"facts": []}
        for bad, err in ((lambda: off.say("new", "ta-IN", "x"), NotRecorded),
                         (lambda: Sarvam(d, "record", .08, sdk).say("a" * 500, "ta-IN", "x"), OutOfCredits)):
            try:
                bad()
                raise AssertionError("should have stopped")
            except err:
                pass
        assert len(calls) == 2  # nothing was called after the limit
    reply = {"text": '{"facts": ['}
    broken = N(chat=N(completions_v2=lambda **k: N(choices=[N(message=N(content=reply["text"]))],
                                                usage=N(prompt_tokens=1000, completion_tokens=400))))
    with tempfile.TemporaryDirectory() as d:  # a bad reply is paid for, written down, and not saved
        s = Sarvam(d, "record", 1, broken)
        try:
            s.chat(msg, {"type": "object"})
            raise AssertionError("bad JSON got through")
        except BadAnswer:
            assert s.spent() > 0 and not list(Path(d).glob("chat-*"))
        reply["text"] = '{"facts": ["हाँ, ₹499"]}'  # live falls back to the saved answer when Sarvam is down
        good = s.chat(msg, {"type": "object"})
        reply["text"] = "{"
        assert Sarvam(d, "live", 1, broken).chat(msg, {"type": "object"}) == good == {"facts": ["हाँ, ₹499"]}
        assert Sarvam(d, "live", 1, N()).chat(msg, {"type": "object"}) == good
    print("client tests passed (offline; no Sarvam call was made)")


if __name__ == "__main__":
    tests()
