"""Tests for written confirmation letters (Ticket 7)."""
import re

import pytest
from fastapi.testclient import TestClient
from test_api import LINES, Page

from api import main, store
from engine.planner import demo
from engine.session import Rescue, fact
from sarvam.client import NotRecorded, Sarvam
from sarvam.letter import PARAGRAPHS, TAMIL, check_paragraph, draft_letter, letters_for

BANNED = re.compile(r"\b(safe|safely|approved|guaranteed?|otp|pin|card)\b", re.IGNORECASE)


class BrokenTranslate(Sarvam):
    def __init__(self, reply):
        super().__init__(mode="replay")
        self.reply = reply

    def translate(self, text, source="en-IN", target="ta-IN"):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply


def test_fixed_paragraphs_have_no_colons_or_banned_words():
    for key, text in PARAGRAPHS.items():
        assert ":" not in text, key
        assert not BANNED.search(text), key


def test_tamil_says_the_same_as_the_english():
    """Aakash approved each pair. Same blanks and one Tamil sentence for each English one, so an edit to one side shows."""
    assert TAMIL.keys() == PARAGRAPHS.keys()
    for key, english in PARAGRAPHS.items():
        assert check_paragraph(english, TAMIL[key], "ta-IN"), key
        assert english.count(".") == TAMIL[key].count("."), key


def test_check_paragraph_rules():
    en = PARAGRAPHS["closing"]
    assert not check_paragraph(en, en, "ta-IN")
    assert not check_paragraph(en, "Please confirm {1} and {2} in English.", "ta-IN")
    assert not check_paragraph(en, "தமிழ் {1} மட்டும்.", "ta-IN")
    assert not check_paragraph(en, "தமிழ் {1} மற்றும் {2} {3}.", "ta-IN")
    assert not check_paragraph(en, "தமிழ் {1} மற்றும் {2}.", "unknown")
    assert check_paragraph(en, "தமிழ் {1} மற்றும் {2}.", "ta-IN")


def _all_five_plan_cases():
    # 1. take_jewel (A), 2. amount_due (B), 3. part_release (C)
    r_part = Rescue(demo(), 25_000)
    r_part.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=2)])
    r_part.hear("B", [fact("takes", "no"), fact("joins", "no")])
    r_part.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499), fact("release_days", amount=2)])

    # 4. closing (C)
    r_close = Rescue(demo(), 25_000)
    r_close.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=2)])
    r_close.hear("B", [fact("takes", "no"), fact("joins", "no")])
    r_close.hear("C", [fact("joins", "no"), fact("frees", "no"), fact("payoff", amount=20_400), fact("release_days", amount=2)])

    # 5. combine (A)
    r_join = Rescue(demo(), 25_000)
    r_join.hear("A", [fact("joins", "yes"), fact("join_fee", amount=1_500), fact("intake_days", amount=3)])
    r_join.hear("B", [fact("joins", "no")])
    r_join.hear("C", [fact("joins", "no"), fact("payoff", amount=20_400)])

    return [
        (r_part, "A", ["bangle 2", "₹1,50,000", "2", "85%", "[Loan number]", "[Borrower name]"]),
        (r_part, "B", ["₹9,000", "₹60,000", "85%", "[Loan number]", "[Borrower name]"]),
        (r_part, "C", ["bangle 2", "₹20,000", "₹499", "2", "[Loan number]", "[Borrower name]"]),
        (r_close, "C", ["₹20,400", "2", "[Loan number]", "[Borrower name]"]),
        (r_join, "A", ["₹2,30,400", "85%", "₹1,500", "3", "[Loan number]", "[Borrower name]"]),
    ]


@pytest.mark.parametrize("rescue, loan, expected", _all_five_plan_cases())
def test_all_five_kinds_keep_numbers_in_tamil(rescue, loan, expected):
    draft = draft_letter(None, rescue, loan, "ta-IN")  # no client: approved Tamil is never sent to be translated
    assert not draft["english_only"] and draft["lang"] == "ta" and draft["translated"]
    assert re.search(r"[\u0B80-\u0BFF]", draft["translated"])
    assert not BANNED.search(draft["english"])
    for token in expected:
        assert token in draft["english"], (loan, token, draft["english"])
        assert token in draft["translated"], (loan, token, draft["translated"])


def test_cash_in_a_combining_letter_is_for_the_combined_loan():
    rescue, loan, _ = _all_five_plan_cases()[4]
    draft = draft_letter(None, rescue, loan, "ta-IN")
    assert "If we pay ₹900 today, our loan of ₹2,30,400 will" in draft["english"]
    assert "₹1,50,000" not in draft["english"] + draft["translated"]  # ₹900 does not fix the loan as it is now


def test_corrupted_or_missing_translation_falls_back_to_english():
    r = Rescue(demo(), 25_000)
    r.hear("A", [fact("joins", "no"), fact("takes", "yes_if")])
    r.hear("B", [fact("takes", "no"), fact("joins", "no")])
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499), fact("release_days", amount=2)])

    for bad in (NotRecorded("missing"), "सिर्फ हिंदी", "English with {1} {2}"):
        draft = draft_letter(BrokenTranslate(bad), r, "C", "hi-IN")
        assert draft["english_only"] is True
        assert draft["translated"] is None
        assert draft["lang"] == "en"
        assert "₹499" in draft["english"]


def test_api_letters_reach_ready_to_start(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http, "judge")
    assert page.now["letters"] == []
    assert http.post(page.url + "/letter", json={"loan": "A", "language": "ta-IN"}).status_code == 409

    page.send("/text", text=LINES["demo"][4]["say"])
    while page.now["phase"] != "done":
        if page.now["phase"] == "readback":
            page.send("/text", text="Haan")
        elif page.now["phase"] == "accept":
            page.send(f"/facts/{page.now['waiting'][0]['id']}", accept=True)
        elif page.now["phase"] == "pause":
            page.send("/go")

    assert [x["loan"] for x in page.now["letters"]] == ["A", "B", "C"]
    for item in page.now["letters"]:
        r = http.post(page.url + "/letter", json={"loan": item["loan"], "language": "ta-IN"})
        assert r.status_code == 200, r.text
        body = r.json()
        assert not body["english_only"] and body["translated"]

    while page.now["next"]["action"] == "get_written":
        n = page.now["next"]
        page.send("/written", loan=n["loan"], what=n["topic"])
    assert page.now["status"] == "ready_to_start"
    assert all(x["confirmed"] for x in page.now["letters"])
    assert letters_for(main.sessions.get(page.now["id"]).call)[0]["confirmed"] is True


def test_refusal_offers_more_time_letter(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="replay"))
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http, "judge")
    page.send("/text", text=LINES["judge"][1]["say"])
    assert page.now["phase"] == "done" and page.now["status"] == "partly_fixed"
    assert page.now["plan"]["unfixed"] == ["B"]

    by_loan = {item["loan"]: item for item in page.now["letters"]}
    assert set(by_loan) == {"A", "B", "C"}
    assert by_loan["B"]["kind"] == "more_time" and by_loan["B"]["next_topic"] is None

    r = http.post(page.url + "/letter", json={"loan": "B", "language": "ta-IN"})
    assert r.status_code == 200, r.text
    draft = r.json()
    assert draft["kind"] == "more_time" and not draft["english_only"] and draft["translated"]
    assert not BANNED.search(draft["english"])
    for token in ("₹60,000", "₹9,000", "14", "[Loan number]", "[Borrower name]"):
        assert token in draft["english"]
        assert token in draft["translated"]

