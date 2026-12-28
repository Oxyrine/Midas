"""Tests for written confirmation letters (Tickets 7, 8, and 9)."""
import hashlib
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from test_api import LINES, Page

from api import main, store
from engine.planner import demo, loan
from engine.session import Rescue, fact
from sarvam.client import Sarvam
from sarvam.letter import (
    CORRECTIONS,
    LANGUAGES,
    PARAGRAPHS,
    TAMIL,
    available_languages,
    check_paragraph,
    draft_letter,
    letters_for,
)

BANNED = re.compile(r"\b(safe|safely|approved|guaranteed?|otp|pin|card)\b", re.IGNORECASE)

HINDI_PARAGRAPHS = {
    "head": "ऋणदाता {1} को, गोल्ड लोन {2} के बारे में।",
    "take_jewel": (
        "हम अपने {2} के लोन के लिए अतिरिक्त सोने के रूप में {1} गिरवी रखना चाहते हैं। "
        "कृपया पुष्टि करें कि जांच के {3} कार्य दिवसों के भीतर आप इसे स्वीकार करेंगे। "
        "कृपया यह भी बताएं कि आपकी {4} सीमा के तहत आप इसका क्या मूल्य देंगे।"
    ),
    "amount_due": (
        "यदि हम आज {1} चुकाते हैं, तो हमारा {2} का लोन आपकी {3} सीमा के भीतर होगा। कृपया इसकी पुष्टि करें। "
        "कृपया यह भी पुष्टि करें कि अभी और कुछ बकाया नहीं है।"
    ),
    "part_release": (
        "कृपया {1} छोड़ दें और हमारा {2} का लोन चालू रखें। रिलीज शुल्क {3} है। "
        "आप {4} कार्य दिवसों के भीतर सोना लौटा देंगे। कृपया इन शर्तों की पुष्टि करें।"
    ),
    "closing": (
        "हम आज यह लोन बंद करना चाहते हैं। कृपया पुष्टि करें कि सभी शुल्कों सहित {1} पूरी राशि है। "
        "कृपया यह भी पुष्टि करें कि भुगतान के {2} कार्य दिवसों के भीतर आप हमारा सारा सोना लौटा देंगे।"
    ),
    "combine": (
        "कृपया हमारे गोल्ड लोन को आपकी {2} सीमा के भीतर {1} के एक लोन में मिला दें। मिलाने का शुल्क {3} है। "
        "यह सोने की जांच के {4} कार्य दिवसों के भीतर हो जाएगा। कृपया इन शर्तों की पुष्टि करें।"
    ),
    "more_time": (
        "हमारा {1} का लोन अपनी सीमा से {2} अधिक है। भुगतान के लिए हमारे पास {3} कार्य दिवस बचे हैं। "
        "कृपया इस राशि की व्यवस्था करने के लिए हमें और समय दें। तब तक कृपया हमारे सोने की नीलामी न करें।"
    ),
    "condition": "आपने बताया था कि आपकी सहमति “{1}” शर्त पर निर्भर है। कृपया लिखित में बताएँ कि यह शर्त पूरी हुई है या नहीं।",
    "sign": "कृपया कोई भी भुगतान करने या सोना ले जाने से पहले लिखित में उत्तर दें। धन्यवाद, {1}।",
}


class ExplodingSDK:
    """Fails immediately if any code tries to call live Sarvam APIs."""

    @property
    def text(self):
        raise AssertionError("must not call live Translate")


def _write_translation(folder: Path, en_para: str, text: str, target: str = "hi-IN") -> Path:
    key = hashlib.sha256(
        json.dumps(["translate", [en_para, "en-IN", target]], sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()[:24]
    path = folder / f"translate-{key}.json"
    path.write_text(json.dumps({"text": text}, ensure_ascii=False), encoding="utf-8")
    return path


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


def test_a_combined_loan_past_a_band_quotes_the_lower_limit():
    """Over Rs 2.5 lakh the usual limit falls to 80%, and the plan already uses that."""
    loans = {"A": loan(200_000, {"necklace": (342_000, False)}), "B": loan(90_000, {"bangle": (102_000, False)})}
    r = Rescue(loans, 50_000)
    r.hear("A", [fact("joins", "yes"), fact("join_fee", amount=500), fact("intake_days", amount=2)])
    r.hear("B", [fact("joins", "no")])
    assert (r.best_plan()["join"]["to"], r.best_plan()["join"]["new_loan"]) == ("A", 290_000)
    english = draft_letter(None, r, "A")["english"]
    assert "80%" in english and "85%" not in english


def test_corrupted_or_missing_translation_falls_back_to_english(tmp_path):
    r = Rescue(demo(), 25_000)
    r.hear("A", [fact("joins", "no"), fact("takes", "yes_if")])
    r.hear("B", [fact("takes", "no"), fact("joins", "no")])
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499), fact("release_days", amount=2)])

    live = Sarvam(tmp_path, mode="live", limit=10, sdk=ExplodingSDK())

    # Missing saved file -> falls back to English with 0 live calls
    draft = draft_letter(live, r, "C", "hi-IN")
    assert draft["english_only"] is True and draft["translated"] is None and draft["lang"] == "en"
    assert "₹499" in draft["english"] and live.spent() == 0.0

    # Bad script, lost blank, or untranslated English -> falls back to English with 0 live calls
    for bad in ("सिर्फ हिंदी", "English with {1} {2}", PARAGRAPHS["part_release"],
                "Please release {1} and keep our loan of {2} open. शुल्क {3}, {4} दिन."):
        _write_translation(tmp_path, PARAGRAPHS["part_release"], bad, "hi-IN")
        draft = draft_letter(live, r, "C", "hi-IN")
        assert draft["english_only"] is True and draft["translated"] is None and draft["lang"] == "en"
        assert "₹499" in draft["english"] and live.spent() == 0.0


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
        page.send("/written", loan=n["loan"], what=n["topic"], condition_met=n["loan"] == "A")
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


def test_api_letter_never_spends_credits_in_live_mode(monkeypatch, tmp_path):
    live = Sarvam(tmp_path, mode="live", limit=10, sdk=ExplodingSDK())
    monkeypatch.setattr(main, "sarvam", live)
    monkeypatch.setattr(main, "sessions", store.Store())
    http = TestClient(main.app, raise_server_exceptions=False)
    page = Page(http, "judge")
    page.send("/answer", answer="no")
    assert page.now["phase"] == "done"
    assert page.now["letter_languages"] == [{"code": "ta-IN", "name": "Tamil"}]

    r = http.post(page.url + "/letter", json={"loan": "C", "language": "hi-IN"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["english_only"] is True
    assert body["translated"] is None
    assert body["lang"] == "en"
    assert live.spent() == 0.0


def test_available_languages_offers_only_complete_saved_languages(tmp_path):
    client = Sarvam(tmp_path, mode="replay")
    assert available_languages(client) == [{"code": "ta-IN", "name": "Tamil"}]

    # all but one of the Hindi paragraphs saved -> Hindi stays hidden
    items = list(PARAGRAPHS.items())
    for key, en_para in items[:-1]:
        _write_translation(tmp_path, en_para, HINDI_PARAGRAPHS[key], "hi-IN")
    assert available_languages(client) == [{"code": "ta-IN", "name": "Tamil"}]

    # Save the last valid Hindi paragraph -> Tamil first, then Hindi
    last_key, last_en = items[-1]
    _write_translation(tmp_path, last_en, HINDI_PARAGRAPHS[last_key], "hi-IN")
    assert available_languages(client) == [
        {"code": "ta-IN", "name": "Tamil"},
        {"code": "hi-IN", "name": "Hindi"},
    ]

    r = Rescue(demo(), 25_000)
    r.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=2)])
    r.hear("B", [fact("takes", "no"), fact("joins", "no")])
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499), fact("release_days", amount=2)])
    draft = draft_letter(client, r, "C", "hi-IN")
    assert not draft["english_only"] and draft["lang"] == "hi" and draft["translated"]
    for token in ("bangle 2", "₹20,000", "₹499", "2", "[Loan number]", "[Borrower name]"):
        assert token in draft["english"]
        assert token in draft["translated"]

    # Corrupt 1 Hindi paragraph -> Hindi disappears and draft falls back to English only
    _write_translation(tmp_path, PARAGRAPHS["part_release"], "बिना रिक्त स्थान", "hi-IN")
    assert available_languages(client) == [{"code": "ta-IN", "name": "Tamil"}]
    assert draft_letter(client, r, "C", "hi-IN")["english_only"] is True


def test_two_jewels_use_comma_outside_english_and_made_up_family(tmp_path):
    for key, en_para in PARAGRAPHS.items():
        _write_translation(tmp_path, en_para, HINDI_PARAGRAPHS[key], "hi-IN")
    client = Sarvam(tmp_path, mode="replay")

    family = {
        "A": loan(150_000, {"necklace": (150_000, True)}, limit=85, deadline=14),
        "C": loan(20_000, {"ring": (30_000, True), "bangle1": (16_000, False), "bangle2": (16_000, False)}, limit=85, deadline=14),
    }
    r = Rescue(family, 25_000)
    r.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=3)])
    r.hear("C", [fact("joins", "no"), fact("frees", "yes"), fact("release_fee", amount=499), fact("release_days", amount=2)])
    assert sorted(n for n, src, to in r.best_plan()["moves"] if src == "C" and to == "A") == ["bangle1", "bangle2"]

    for target, loan_id, numbers in (
        ("ta-IN", "C", ("₹20,000", "₹499", "2")),
        ("hi-IN", "C", ("₹20,000", "₹499", "2")),
        ("ta-IN", "A", ("₹1,50,000", "3", "85%")),
        ("hi-IN", "A", ("₹1,50,000", "3", "85%")),
    ):
        draft = draft_letter(client, r, loan_id, target)
        assert not draft["english_only"] and draft["translated"]
        assert not BANNED.search(draft["english"])
        assert "bangle 1 and bangle 2" in draft["english"]
        assert "bangle 1, bangle 2" in draft["translated"]
        assert " and " not in draft["translated"]
        for token in (*numbers, "[Loan number]", "[Borrower name]"):
            assert token in draft["english"]
            assert token in draft["translated"]


MONEY_WORD = r"\s*(?:रुपये|रुपए|रूपये|पैसे|రూపాయ|ರೂಪಾಯಿ|രൂപ|টাকা|রুপি|રૂપિયા|ਰੁਪਏ|ଟଙ୍କା|ପଇସା)"


def _all_letters():
    short = Rescue(demo(), 25_000)
    short.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=2)])
    short.hear("B", [fact("takes", "no"), fact("joins", "no")])
    short.hear("C", [fact("joins", "no"), fact("frees", "no"), fact("payoff", amount=20_400), fact("release_days", amount=2)])
    return [*_all_five_plan_cases(), (short, "B", ["₹60,000", "₹9,000", "14", "[Loan number]", "[Borrower name]"])]


@pytest.mark.parametrize("code", [c for c in LANGUAGES if c != "ta-IN"])
def test_saved_letters_keep_every_number_in_every_language(code):
    client = Sarvam(mode="replay")
    for rescue, loan_id, expected in _all_letters():
        draft = draft_letter(client, rescue, loan_id, code)
        text = draft["translated"]
        assert not draft["english_only"] and draft["lang"] == LANGUAGES[code][1] and LANGUAGES[code][2].search(text)
        assert not BANNED.search(draft["english"])
        for token in expected:
            assert token in draft["english"], (loan_id, token)
            assert token in text, (loan_id, token, text)
        # Translate guessed that some blanks were money, and wrote "85% rupees" and "bangle 2 rupees"
        assert not re.search(r"(?:%|bangle 2|\])" + MONEY_WORD, text), text


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_made_up_family_keeps_its_numbers_in_every_language(code):
    r = Rescue({
        "A": loan(150_000, {"necklace": (150_000, True)}, limit=85, deadline=14),
        "C": loan(20_000, {"ring": (30_000, True), "bangle1": (16_000, False), "bangle2": (16_000, False)}, limit=85, deadline=14),
    }, 25_000)
    r.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=3)])
    r.hear("C", [fact("joins", "no"), fact("frees", "yes"), fact("release_fee", amount=1_750), fact("release_days", amount=6)])
    for loan_id, numbers in (("A", ["₹1,50,000", "3", "85%"]), ("C", ["₹20,000", "₹1,750", "6"])):
        text = draft_letter(Sarvam(mode="replay"), r, loan_id, code)["translated"]
        for token in (*numbers, "bangle 1, bangle 2", "[Loan number]", "[Borrower name]"):
            assert token in text, (loan_id, token, text)


@pytest.mark.parametrize("code", LANGUAGES)
def test_a_condition_reaches_the_letter_in_every_language(code):
    r = _all_five_plan_cases()[0][0]
    draft = draft_letter(Sarvam(mode="replay"), r, "A", code, {("A", "takes"): "Manager must approve the value"})
    assert not draft["english_only"]
    for text in (draft["english"], draft["translated"]):
        assert re.search(r"[“\"]Manager must approve the value[”\"]", text), text
    assert "Manager" not in draft_letter(Sarvam(mode="replay"), r, "A", code)["translated"]


@pytest.mark.parametrize("said, kept", [("checking ke baad le sakte hain.", "checking ke baad le sakte hain"), (" After testing the gold।  ", "After testing the gold"),
                                        ("Only if you pay ₹1,500 (cash)...", "Only if you pay ₹1,500 (cash)"), ("...", "[what the condition is]")])
def test_a_quoted_condition_loses_its_own_full_stop(said, kept):
    r = _all_five_plan_cases()[0][0]
    draft = draft_letter(Sarvam(mode="replay"), r, "A", "ta-IN", {("A", "takes"): said})
    assert f"“{kept}”. Please" in draft["english"] and f"“{kept}” என்ற" in draft["translated"]


def test_all_ten_languages_are_offered_tamil_first():
    assert [x["code"] for x in available_languages(Sarvam(mode="replay"))] == list(LANGUAGES)


def test_every_correction_still_changes_something():
    client = Sarvam(mode="replay")
    for (code, key), pairs in CORRECTIONS.items():
        text = client.translate(PARAGRAPHS[key], target=code)
        for wrong, right in pairs:
            assert text.count(wrong) == 1, (code, key, wrong, text)
            text = text.replace(wrong, right)
        assert check_paragraph(PARAGRAPHS[key], text, code), (code, key)


@pytest.mark.parametrize("days, words", [(1, "within 1 working day of"), (2, "within 2 working days of"), (11, "within 11 working days of")])
def test_one_day_is_not_plural(days, words):
    rescue = Rescue(demo(), 25_000)
    rescue.hear("A", [fact("joins", "no"), fact("takes", "yes_if"), fact("intake_days", amount=2)])
    rescue.hear("B", [fact("takes", "no"), fact("joins", "no")])
    rescue.hear("C", [fact("joins", "no"), fact("frees", "no"), fact("payoff", amount=20_400), fact("release_days", amount=days)])
    assert words in draft_letter(None, rescue, "C")["english"]


def test_a_visitor_can_read_a_sample_letter_before_any_call(monkeypatch):
    monkeypatch.setattr(main, "sarvam", Sarvam(mode="live", limit=10, sdk=ExplodingSDK()))
    http = TestClient(main.app, raise_server_exceptions=False)
    english = set()
    for code, (name, lang, _) in LANGUAGES.items():
        r = http.get("/api/sample-letter", params={"language": code})
        assert r.status_code == 200, r.text
        letter = r.json()
        assert (letter["language_name"], letter["lang"], letter["english_only"]) == (name, lang, False)
        for figure in ("₹1,50,000", "85%"):
            assert figure in letter["translated"] and figure in letter["english"]
        english.add(letter["english"])
    assert len(english) == 1  # the same letter in every language
    assert http.get("/api/sample-letter", params={"language": "fr-FR"}).status_code == 422
