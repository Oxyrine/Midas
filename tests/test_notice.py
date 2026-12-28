"""Tests for reading lender notices (Ticket 10)."""
import asyncio
import threading
from pathlib import Path

import httpx
from fastapi.testclient import TestClient
from test_api import Page

from api import main, store
from sarvam.client import Sarvam
from sarvam.intake import from_notice

PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 80
SAMPLE = Path("data/sample_notice.png")


class FakeNoticeClient(Sarvam):
    def __init__(self, fields):
        super().__init__(mode="replay")
        self.fields = fields

    def read_notice(self, data, name, mime, schema, language="en-IN", wait=60):
        return {"fields": self.fields}


def figures(result):
    return {k: v for k, v in result.items() if k not in ("lines", "check")}


def test_sample_notice_replay():
    result = from_notice(Sarvam(mode="replay"), SAMPLE.read_bytes(), "image/png")
    assert result["lines"] == {
        "gold_value": "Present value of gold Rs 1,50,000",  # the same figure as the balance, told apart by its words
        "owed": "Amount owed today Rs 1,50,000",
        "demand": "Amount to be paid now Rs 22,500",
        "deadline_days": "Pay within 14 working days",
        "limit": "Loan-to-value limit 85%",
    }
    assert result["check"] == {}  # nothing in the sample is doubtful
    assert figures(result) == {
        "lender": "Lender A Gold Loans",
        "jewel": "necklace",
        "gold_value": 150_000,
        "owed": 150_000,
        "demand": 22_500,
        "deadline_days": 14,
        "limit": 85,
    }


def test_numbers_not_in_text_are_dropped():
    fake = FakeNoticeClient({
        "text": "Loan owed Rs 1,50,000. Limit 85%. Pay within 14 working days.",
        "lender": "Demo Lender",
        "jewel": "One gold ring",
        "gold_value": 180_000,  # not in text -> must be dropped
        "owed": 150_000,
        "demand": 22_500,       # not in text -> must be dropped
        "deadline_days": 14,
        "limit": 85,
    })
    assert figures(from_notice(fake, PNG, "image/png")) == {
        "lender": "Demo Lender",
        "jewel": "ring",
        "gold_value": None,
        "owed": 150_000,
        "demand": None,
        "deadline_days": 14,
        "limit": 85,
    }


def test_missing_fields_stay_empty():
    fake = FakeNoticeClient({"text": "Short notice with no figures."})
    assert figures(from_notice(fake, PNG, "image/png")) == {
        "lender": None,
        "jewel": None,
        "gold_value": None,
        "owed": None,
        "demand": None,
        "deadline_days": None,
        "limit": None,
    }


def read(text, **fields):
    return from_notice(FakeNoticeClient({"text": text} | fields), PNG, "image/png")


def test_a_payment_asked_for_is_not_the_balance():
    got = read("Pay Rs 22,500 now to regularise your account.", demand=22_500)
    assert got["owed"] is None and "does not say what you still owe" in got["check"]["owed"]
    got = read("Pay Rs 22,500 now to regularise your account.", demand=22_500, owed=22_500)  # the reader used it twice
    assert "only the payment" in got["check"]["owed"]
    # a lender that calls in the whole loan prints the figure twice, and that is no mistake
    got = read("Balance Rs 60,000. Pay Rs 60,000 now.", demand=60_000, owed=60_000)
    assert "owed" not in got["check"]


def test_two_day_counts_or_two_dates_need_a_look():
    got = read("Pay within 14 working days. Auction after 7 working days.", deadline_days=14)
    assert got["lines"]["deadline_days"] == "Pay within 14 working days"
    assert "14" in got["check"]["deadline_days"] and "7" in got["check"]["deadline_days"]
    got = read("Notice date 25 December 2026. Pay by 08/01/2027.")
    assert "25 December 2026" in got["check"]["deadline_days"] and "08/01/2027" in got["check"]["deadline_days"]
    assert read("Notice date 25 December 2026. Pay within 14 working days.", deadline_days=14)["check"] == {}
    assert "working days" in read("Pay within 14 days.", deadline_days=14)["check"]["deadline_days"]


def test_a_figure_that_looks_ten_times_too_big_needs_a_look():
    text = "Value of gold Rs {}. Amount owed Rs {}. Pay Rs {} now."
    assert "gold_value" in read(text.format("15,00,000", "1,50,000", "22,500"), gold_value=1_500_000, owed=150_000, demand=22_500)["check"]
    assert "owed" in read(text.format("1,50,000", "15,00,000", "22,500"), gold_value=150_000, owed=1_500_000, demand=22_500)["check"]
    assert "demand" in read(text.format("1,50,000", "1,50,000", "2,25,000"), gold_value=150_000, owed=150_000, demand=225_000)["check"]
    assert read(text.format("1,50,000", "1,50,000", "22,500"), gold_value=150_000, owed=150_000, demand=22_500)["check"] == {}


def test_the_source_line_is_short_even_without_capitals():
    got = read("dear sir we write to tell you about the loan and that the balance still owed is rs 60,000 today", owed=60_000)
    assert got["lines"]["owed"].endswith("owed is rs 60,000") and len(got["lines"]["owed"].split()) <= 8


def test_sample_notice_endpoint_does_not_change_session(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http)
    before = page.now

    img = http.get("/api/sample-notice.png")
    assert img.status_code == 200 and img.headers["content-type"] == "image/png"

    r = http.post(page.url + "/notice/sample")
    assert r.status_code == 200, r.text
    assert r.json()["owed"] == 150_000 and r.json()["jewel"] == "necklace"
    assert http.get(page.url).json() == before


JPEG = b"\xff\xd8\xff\xe0" + b"\0" * 80
WEBP = b"RIFF\x50\x00\x00\x00WEBP" + b"\0" * 80


def test_upload_notice_validation_and_limit(monkeypatch, caplog):
    calls = []

    class CountingClient(Sarvam):
        def read_notice(self, data, name, mime, schema, language="en-IN", wait=60):
            calls.append((name, mime, len(data)))
            return {"fields": {
                "text": "Owed Rs 75,000. Gold value Rs 90,000. Limit 80%. Pay within 10 working days.",
                "lender": "Upload Lender",
                "jewel": "One gold chain",
                "gold_value": 90_000,
                "owed": 75_000,
                "demand": None,
                "deadline_days": 10,
                "limit": 80,
            }}

    monkeypatch.setattr(main, "sarvam", CountingClient(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http)
    before = page.now
    assert page.now["notices_left"] == 2

    # Missing tick box -> 400, 0 calls
    r = http.post(page.url + "/notice", content=PNG, headers={"Content-Type": "image/png"})
    assert r.status_code == 400 and not calls
    r = http.post(page.url + "/notice?made_up=false", content=PNG, headers={"Content-Type": "image/png"})
    assert r.status_code == 400 and not calls

    # Bad MIME / magic bytes / too small / oversize -> 415 or 413, 0 calls
    for data, mime, status in (
        (b"<html>not an image</html>" * 5, "image/png", 415),
        (b"%PDF-1.4" + b"\0" * 80, "application/pdf", 415),
        (b"\x1aE\xdf\xa3" + b"\0" * 80, "image/png", 415),
        (PNG[:20], "image/png", 415),
        (b"", "image/png", 415),
        (PNG + b"\0" * 2_500_000, "image/png", 413),
    ):
        r = http.post(page.url + "/notice?made_up=true", content=data, headers={"Content-Type": mime})
        assert r.status_code == status, (mime, status, r.text)
    assert not calls and main.sessions.get(page.now["id"]).notices == 0

    # Valid JPEG and WebP succeed (2 allowed per rescue)
    r1 = http.post(page.url + "/notice?made_up=true", content=JPEG, headers={"Content-Type": "image/jpeg"})
    assert r1.status_code == 200 and r1.json()["notices_left"] == 1 and r1.json()["owed"] == 75_000
    r2 = http.post(page.url + "/notice?made_up=true", content=WEBP, headers={"Content-Type": "image/webp"})
    assert r2.status_code == 200 and r2.json()["notices_left"] == 0 and r2.json()["jewel"] == "chain"
    assert len(calls) == 2

    # 3rd upload refused with 429, no extra call
    r3 = http.post(page.url + "/notice?made_up=true", content=PNG, headers={"Content-Type": "image/png"})
    assert r3.status_code == 429 and len(calls) == 2
    assert http.get(page.url).json() == before | {"notices_left": 0}


def test_upload_notice_failure_returns_503_without_key_leak(monkeypatch, caplog):
    class FailingClient(Sarvam):
        def read_notice(self, *a, **k):
            raise RuntimeError("key 987654321 rejected")

    monkeypatch.setattr(main, "sarvam", FailingClient(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http)
    before = page.now
    r = http.post(page.url + "/notice?made_up=true", content=PNG, headers={"Content-Type": "image/png"})
    assert r.status_code == 503 and "987654321" not in caplog.text and "987654321" not in r.text
    assert http.get(page.url).json() == before | {"notices_left": 1}


def test_a_slow_notice_does_not_hold_up_other_visitors(monkeypatch):
    others_served = threading.Event()

    def slow(*_):
        assert others_served.wait(5), "the server did nothing else while it read the notice"
        return {}

    monkeypatch.setattr(main, "from_notice", slow)
    monkeypatch.setattr(main, "sessions", store.Store())

    async def visit():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main.app), base_url="http://midas") as http:
            sid = (await http.post("/api/sessions", json={})).json()["id"]
            upload = asyncio.create_task(http.post(f"/api/sessions/{sid}/notice?made_up=true", content=PNG, headers={"Content-Type": "image/png"}))
            await asyncio.sleep(0.1)
            await http.get("/api/health")
            others_served.set()
            return (await upload).status_code

    assert asyncio.run(visit()) == 200
