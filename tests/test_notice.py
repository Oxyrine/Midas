"""Tests for reading lender notices (Ticket 10)."""
from pathlib import Path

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


def test_sample_notice_replay():
    result = from_notice(Sarvam(mode="replay"), SAMPLE.read_bytes(), "image/png")
    assert result == {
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
    assert from_notice(fake, PNG, "image/png") == {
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
    assert from_notice(fake, PNG, "image/png") == {
        "lender": None,
        "jewel": None,
        "gold_value": None,
        "owed": None,
        "demand": None,
        "deadline_days": None,
        "limit": None,
    }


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
