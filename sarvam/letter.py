"""Drafts written confirmation letters from fixed paragraphs. Numbers and blanks are filled in by code.

Only the fixed English paragraphs are sent to Sarvam Translate, once per language, and saved in recordings/.
A letter falls back to English only if a translation is missing, drops or changes a blank, or is not in the target script.
"""
import re
from collections import Counter

from engine.planner import needs
from engine.session import family_cover
from sarvam.wording import rupees

BLANK = re.compile(r"\{\d+\}")

LANGUAGES = {
    "ta-IN": ("Tamil", "ta", re.compile(r"[\u0B80-\u0BFF]")),
    "hi-IN": ("Hindi", "hi", re.compile(r"[\u0900-\u097F]")),
    "te-IN": ("Telugu", "te", re.compile(r"[\u0C00-\u0C7F]")),
    "kn-IN": ("Kannada", "kn", re.compile(r"[\u0C80-\u0CFF]")),
    "ml-IN": ("Malayalam", "ml", re.compile(r"[\u0D00-\u0D7F]")),
    "mr-IN": ("Marathi", "mr", re.compile(r"[\u0900-\u097F]")),
    "bn-IN": ("Bengali", "bn", re.compile(r"[\u0980-\u09FF]")),
    "gu-IN": ("Gujarati", "gu", re.compile(r"[\u0A80-\u0AFF]")),
    "pa-IN": ("Punjabi", "pa", re.compile(r"[\u0A00-\u0A7F]")),
    "od-IN": ("Odia", "or", re.compile(r"[\u0B00-\u0B7F]")),
}

# Fixed English paragraphs. Keep free of colons, which made Sarvam Translate return English unchanged.
PARAGRAPHS = {
    "head": "To Lender {1}, regarding gold loan {2}.",
    "take_jewel": (
        "Please confirm in writing that you will accept {1} as additional gold on this loan of {2} "
        "within {3} working days of testing, and state the value placed on the gold under your {4} limit."
    ),
    "amount_due": (
        "Please confirm in writing that paying {1} today brings this loan of {2} "
        "within your {3} limit with no other charges due now."
    ),
    "part_release": (
        "Please confirm in writing that you will release {1} while keeping this loan of {2} open, "
        "for a release fee of {3}, and return the gold within {4} working days."
    ),
    "closing": (
        "Please confirm in writing that {1} is the full closing amount to end this loan today "
        "with all charges included, and that all pledged gold will be returned within {2} working days of payment."
    ),
    "combine": (
        "Please confirm in writing your offer to combine our gold loans into one loan of {1} "
        "under your {2} limit, for a combining fee of {3}, within {4} working days of testing the gold."
    ),
    "more_time": (
        "Our loan of {1} is currently short of its limit by {2}, with {3} working days remaining. "
        "Please grant us additional time in writing to arrange this amount and hold any auction action meanwhile."
    ),
    "sign": "Please reply in writing with these terms before any payment or gold move is made. Sincerely, {1}.",
}

TITLES = {
    "take_jewel": "Take the extra jewel",
    "amount_due": "Exact amount due",
    "part_release": "Part-release terms",
    "closing": "Closing amount",
    "combine": "Combining offer",
    "more_time": "Ask for more time",
}


def check_paragraph(english: str, translated: str, target: str) -> bool:
    """True only when translated text is in the target script and keeps every {n} blank untouched."""
    if target not in LANGUAGES or not isinstance(translated, str):
        return False
    if translated.strip() == english.strip():
        return False
    if Counter(BLANK.findall(english)) != Counter(BLANK.findall(translated)):
        return False
    stripped = BLANK.sub("", translated)
    if "{" in stripped or "}" in stripped:
        return False
    return bool(LANGUAGES[target][2].search(translated))


def _fill(template: str, values: list[str]) -> str:
    return BLANK.sub(lambda m: values[int(m.group()[1:-1]) - 1], template)


def _display_jewel(name: str) -> str:
    return re.sub(r"(\D)(\d+)$", r"\1 \2", name.strip())


def _join_names(names: list[str]) -> str:
    shown = [_display_jewel(n) for n in names]
    if not shown:
        return "the extra jewel"
    if len(shown) == 1:
        return shown[0]
    return ", ".join(shown[:-1]) + " and " + shown[-1]


def _grouped_needs(rescue) -> list[tuple[str, list[str]]]:
    p = rescue.best_plan()
    needed = sorted(needs(p, rescue.loans))
    order: list[str] = []
    by_loan: dict[str, list[str]] = {}
    for what, loan in needed:
        if loan not in by_loan:
            order.append(loan)
            by_loan[loan] = []
        by_loan[loan].append(what)
    return [(loan, by_loan[loan]) for loan in order]


def _body_keys(topics: list[str]) -> list[str]:
    keys: list[str] = []
    if any(t == "written refinance offer" for t in topics):
        keys.append("combine")
    if any(t == "payoff quote" for t in topics):
        keys.append("closing")
    elif any(t == "part-release terms" for t in topics):
        keys.append("part_release")
    if any(t == "exact amount due" for t in topics):
        keys.append("amount_due")
    if any(t.startswith("accept ") for t in topics):
        keys.append("take_jewel")
    return keys


def _title_for(keys: list[str]) -> str:
    return " and ".join(TITLES[k] for k in keys if k in TITLES) or "Written confirmation"


def _values_for(key: str, rescue, loan: str, topics: list[str]) -> list[str]:
    p = rescue.best_plan()
    info = rescue.loans[loan]
    joined = p.get("join")
    if key == "head":
        return [loan, "[Loan number]"]
    if key == "sign":
        return ["[Borrower name]"]
    if key == "combine":
        fee = rupees(joined["fee"]) if (loan, "join_fee") in rescue.known else "[combining fee]"
        return [rupees(joined["new_loan"]), f"{info['limit']}%", fee, str(info["intake_days"])]
    if key == "closing":
        return [rupees(info["payoff"]), str(info["release_days"])]
    if key == "part_release":
        moved_out = [n for n, src, _ in p["moves"] if src == loan]
        fee = rupees(info["release_fee"]) if (loan, "release_fee") in rescue.known else "[release fee]"
        days = str(info["release_days"]) if (loan, "release_days") in rescue.known else "[working days]"
        return [_join_names(moved_out), rupees(info["owed"]), fee, days]
    if key == "amount_due":
        return [rupees(p["pay"][loan]), rupees(info["owed"]), f"{info['limit']}%"]
    if key == "take_jewel":
        moved_in = [n for n, _, to in p["moves"] if to == loan]
        names = moved_in or [t[7:] for t in topics if t.startswith("accept ")]
        return [_join_names(names), rupees(info["owed"]), str(info["intake_days"]), f"{info['limit']}%"]
    if key == "more_time":
        short = max(0, -family_cover({loan: info}))
        return [rupees(info["owed"]), rupees(short), str(info["deadline"])]
    raise KeyError(key)


def letters_for(call) -> list[dict]:
    """Ordered list of letters available when a call has finished."""
    if call.phase != "done":
        return []
    rescue = call.rescue
    out = []
    seen: set[str] = set()
    for loan, topics in _grouped_needs(rescue):
        seen.add(loan)
        confirmed = all((w, loan) in rescue.written for w in topics)
        next_topic = call.now[2] if call.now[:2] == ("get_written", loan) else None
        keys = _body_keys(topics)
        out.append({
            "loan": loan,
            "kind": "plan",
            "title": _title_for(keys),
            "confirmed": confirmed,
            "next_topic": next_topic,
        })
    for loan in rescue.best_plan()["unfixed"]:
        if loan not in seen:
            out.append({
                "loan": loan,
                "kind": "more_time",
                "title": TITLES["more_time"],
                "confirmed": False,
                "next_topic": None,
            })
    return out


def draft_letter(client, rescue, loan: str, language: str = "ta-IN") -> dict:
    """Build English and translated confirmation letter text for one lender."""
    p = rescue.best_plan()
    grouped = dict(_grouped_needs(rescue))
    if loan in grouped:
        topics = grouped[loan]
        body_keys = _body_keys(topics)
        kind = "plan"
        title = _title_for(body_keys)
    elif loan in p["unfixed"]:
        topics = []
        body_keys = ["more_time"]
        kind = "more_time"
        title = TITLES["more_time"]
    else:
        raise KeyError(loan)
    keys = ["head", *body_keys, "sign"]

    english_parts = []
    translated_parts: list[str] | None = [] if language in LANGUAGES else None
    for key in keys:
        en_para = PARAGRAPHS[key]
        values = _values_for(key, rescue, loan, topics)
        english_parts.append(_fill(en_para, values))
        if translated_parts is not None:
            try:
                tr_para = client.translate(en_para, target=language)
            except Exception:  # noqa: BLE001 - fall back to English only on any translation failure
                translated_parts = None
                continue
            if not check_paragraph(en_para, tr_para, language):
                translated_parts = None
                continue
            translated_parts.append(_fill(tr_para, values))

    lang_name, html_lang = (LANGUAGES[language][0], LANGUAGES[language][1]) if language in LANGUAGES else ("English", "en")
    english_only = translated_parts is None
    return {
        "loan": loan,
        "kind": kind,
        "title": title,
        "language": language,
        "lang": "en" if english_only else html_lang,
        "language_name": "English" if english_only else lang_name,
        "english": "\n\n".join(english_parts),
        "translated": None if english_only else "\n\n".join(translated_parts),
        "english_only": english_only,
    }
