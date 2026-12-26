import json
from types import SimpleNamespace as N

import httpx
import pytest
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from sarvam import client
from sarvam.client import BadAnswer, NoticeUnread, Sarvam

ASK = [{"role": "user", "content": "नमस्ते"}]
SCHEMA = {"type": "object"}


def chat_sdk(reply):
    def completions(**_):
        if isinstance(reply, Exception):
            raise reply
        return N(choices=[N(message=N(content=reply))], usage=N(prompt_tokens=100, completion_tokens=20))
    return N(chat=N(completions_v2=completions))


def test_supplied_tests():
    client.tests()


def test_saves_tamil_and_hindi(tmp_path):
    sdk = N(text=N(translate=lambda **_: N(translated_text="வணக்கம்")),
            speech_to_text=N(transcribe=lambda **_: N(transcript="हाँ, ₹499", language_code="hi-IN")))
    for s in (Sarvam(tmp_path, "record", 1, sdk), Sarvam(tmp_path, "replay", 0)):
        assert s.translate("Hello") == "வணக்கம்"
        assert s.hear(b"clip", 3)["text"] == "हाँ, ₹499"


def test_bad_json_is_billed_not_saved(tmp_path):
    s = Sarvam(tmp_path, "record", 1, chat_sdk('{"facts": ['))
    with pytest.raises(BadAnswer):
        s.chat(ASK, SCHEMA)
    assert s.spent() > 0 and not list(tmp_path.glob("chat-*.json"))


def test_live_falls_back_to_saved(tmp_path):
    saved = Sarvam(tmp_path, "record", 1, chat_sdk('{"facts": []}')).chat(ASK, SCHEMA)
    assert Sarvam(tmp_path, "live", 1, chat_sdk(ConnectionError("no wi-fi"))).chat(ASK, SCHEMA) == saved


def test_chat_does_not_retry(tmp_path):
    """Through the real SDK, which retries a 503 twice unless told not to."""
    calls = []

    def busy(request):
        calls.append(request.extensions["timeout"]["read"])
        return httpx.Response(503, json={"error": {"message": "busy"}})
    sdk = SarvamAI(api_subscription_key="none", httpx_client=httpx.Client(transport=httpx.MockTransport(busy)))
    with pytest.raises(Exception, match="busy"):
        Sarvam(tmp_path, "record", 1, sdk).chat(ASK, SCHEMA)
    assert calls == [8]


@pytest.mark.parametrize("problem, charged", [
    (httpx.ReadTimeout("slow"), True),      # Sarvam may have finished the work and billed it
    (httpx.Response(500, json={}), True),
    (httpx.ConnectError("no wi-fi"), False),
    (httpx.Response(403, json={}), False),
])
def test_failed_call_counts_unless_surely_free(tmp_path, problem, charged):
    def network(request):
        if isinstance(problem, Exception):
            raise problem
        return problem
    sdk = SarvamAI(api_subscription_key="none", httpx_client=httpx.Client(transport=httpx.MockTransport(network)))
    s = Sarvam(tmp_path, "record", 1, sdk)
    with pytest.raises((ApiError, httpx.HTTPError)):
        s.chat(ASK, SCHEMA)
    assert (s.spent() > 0) is charged and s.held == 0


@pytest.mark.parametrize("problem", [ApiError(status_code=429), httpx.ConnectError("no wi-fi")])
def test_notice_is_charged_once_sent(tmp_path, problem):
    def get_status(**_):
        raise problem
    sdk = N(doc_ai=N(extract=lambda **_: N(job_id="j"), get_status=get_status))
    s = Sarvam(tmp_path, "record", 2, sdk)
    with pytest.raises(NoticeUnread):
        s.read_notice(b"page", "notice.png", "image/png", SCHEMA)
    assert s.spent() == 1


def fake_network(reply, seen):
    def handle(request):
        seen.append((request.url.path, request.content, request.extensions["timeout"]["read"]))
        return httpx.Response(200, json=reply)
    return SarvamAI(api_subscription_key="none", httpx_client=httpx.Client(transport=httpx.MockTransport(handle)))


def test_chat_uses_token_factory(tmp_path):
    seen = []
    reply = {"id": "1", "object": "chat.completion", "created": 1, "model": "sarvam-105b", "choices": [
        {"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"facts": []}'}}],
        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}
    s = Sarvam(tmp_path, "record", 1, fake_network(reply, seen))
    assert s.chat(ASK, SCHEMA) == {"facts": []}
    path, body, _ = seen[0]
    assert path == "/v2/chat/completions" and json.loads(body)["reasoning_effort"] is None


def test_prism(tmp_path):
    seen = []
    odds = {"yes": 0.2, "no": 0.8}
    reply = {"model": "sarvam-prism", "usage": {"input_tokens": 250_000, "output_tokens": 0},
             "answers": {"frees": {"type": "choice", "choice": "no", "confidence": 0.6, "probabilities": odds}}}
    question = {"frees": {"type": "choice", "instructions": "?", "criteria": {"yes": "agrees", "no": "refuses"}}}
    s = Sarvam(tmp_path, "record", 2, fake_network(reply, seen))
    assert s.decide("नहीं", question)["frees"]["probabilities"] == odds
    assert s.spent() == 1  # 4 credits per million tokens
    assert seen[0][0] == "/v2/systemone" and seen[0][2] == 3
    assert Sarvam(tmp_path, "replay", 0).decide("नहीं", question)["frees"]["choice"] == "no"


def test_dictate(tmp_path):
    seen = []
    reply = {"request_id": "1", "model": "d", "transcript": "அம் ஒரு", "text": "ஒரு", "corrections": [],
             "usage": {"audio_duration_s": 6, "words": 2},
             "output": {"text": '{"owed": 60000}', "usage": {"llm_input_tokens": 1, "llm_output_tokens": 1}}}
    s = Sarvam(tmp_path, "record", 1, fake_network(reply, seen))
    assert s.dictate(b"clip", 6, "audio/webm", "Return JSON") == {
        "transcript": "அம் ஒரு", "text": "ஒரு", "output": '{"owed": 60000}', "degraded": False}
    assert seen[0][0] == "/v2/dictate" and s.spent() == 0.05
    with pytest.raises(ValueError):
        s.dictate(b"clip", 31, "audio/webm")


def test_untranslated_text_is_refused_and_not_saved(tmp_path):
    """Seen on 25 Dec: a Tamil request with a colon in it came back in English, as a success."""
    sdk = N(text=N(translate=lambda input, **_: N(translated_text=input + " ")))
    s = Sarvam(tmp_path, "record", 1, sdk)
    with pytest.raises(BadAnswer):
        s.translate("Please confirm: the fee is ₹499.")
    assert s.spent() > 0 and not list(tmp_path.glob("translate-*.json"))


def test_reply_that_only_lacks_its_last_bracket(tmp_path):
    """Seen on 25 Dec: a finished list, then blank space until the token limit."""
    s = Sarvam(tmp_path, "record", 1, chat_sdk('{"facts": [{"amount": 499}]' + "\n\t" * 300))
    assert s.chat(ASK, SCHEMA) == {"facts": [{"amount": 499}]} == Sarvam(tmp_path, "replay", 0).chat(ASK, SCHEMA)
