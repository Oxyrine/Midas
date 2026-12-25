from types import SimpleNamespace as N

import httpx
import pytest
from sarvamai import SarvamAI

from sarvam import client
from sarvam.client import BadAnswer, Sarvam

ASK = [{"role": "user", "content": "नमस्ते"}]
SCHEMA = {"type": "object"}


def chat_sdk(reply):
    def completions(**_):
        if isinstance(reply, Exception):
            raise reply
        return N(choices=[N(message=N(content=reply))], usage=N(prompt_tokens=100, completion_tokens=20))
    return N(chat=N(completions=completions))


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
