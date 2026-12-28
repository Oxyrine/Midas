"""Reads a lender's notice, or one loan described aloud, into loan fields for the visitor to check before anything is planned.

Every number from Document AI or Dictate is kept only if it also appears in the words they returned.
Missing or unsupported fields stay None so the visitor sees an empty box, never a guessed number.
"""
import json
import re

from engine.session import heard_numbers
from engine.trace import odd

LEAST_IMAGE = 64
IMAGE_EXTS = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}

NOTICE_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "description": "All printed text from the notice, verbatim"},
        "lender": {"type": "string", "description": "Name of the lender"},
        "jewel": {"type": "string", "description": "The pledged jewel described on the notice"},
        "gold_value": {"type": "integer", "description": "Present value of the pledged gold, in rupees"},
        "owed": {"type": "integer", "description": "Amount owed today, in rupees"},
        "demand": {"type": "integer", "description": "Amount to be paid now, in rupees"},
        "deadline_days": {"type": "integer", "description": "Working days allowed to pay"},
        "limit": {"type": "integer", "description": "Loan-to-value limit, in percent"},
    },
}

LOAN_RULES = (
    "The speaker describes one gold loan. Return JSON only: "
    '{"jewel": string or null, "gold_value": rupees or null, "owed": rupees or null, "deadline_days": number or null, "limit": percent or null}. '
    "jewel is the pledged jewel in one or two English words, such as chain or bangle. gold_value is what the gold is worth. "
    "owed is what is owed on the loan. deadline_days is the working days left to pay. "
    "Use only what the speaker finally said, and null for anything they did not say.")

RANGES = {
    "gold_value": (1, 10_000_000),
    "owed": (1, 10_000_000),
    "demand": (0, 10_000_000),
    "deadline_days": (0, 365),
    "limit": (1, 85),
}

_JEWEL_PREFIX = re.compile(r"^(?:(?:one|a|1)\s+)?(?:gold\s+)?", re.IGNORECASE)


class NoLoan(ValueError):
    """The words held no loan details."""


class BadImage(ValueError):
    """The upload is not a supported PNG, JPEG or WebP image."""


def check_image(data: bytes, mime: str) -> str:
    """Validate magic bytes against the claimed MIME type and return the file extension."""
    mime = (mime or "").split(";")[0].strip().lower()
    if mime not in IMAGE_EXTS:
        raise BadImage("only PNG, JPEG or WebP images can be read")
    if len(data) < LEAST_IMAGE:
        raise BadImage("that image is too small")
    ok = (
        (mime == "image/png" and data.startswith(b"\x89PNG\r\n\x1a\n"))
        or (mime == "image/jpeg" and data.startswith(b"\xff\xd8\xff"))
        or (mime == "image/webp" and len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP")
    )
    if not ok:
        raise BadImage("only PNG, JPEG or WebP images can be read")
    return IMAGE_EXTS[mime]


def _int_value(raw) -> int | None:
    if isinstance(raw, bool) or raw is None:
        return None
    if isinstance(raw, int):
        return raw
    if isinstance(raw, str):
        cleaned = re.sub(r"[^0-9-]", "", raw)
        if re.fullmatch(r"-?\d+", cleaned):
            return int(cleaned)
    return None


def _tidy_jewel(raw) -> str | None:
    if not isinstance(raw, str):
        return None
    cleaned = _JEWEL_PREFIX.sub("", raw.strip()).strip()
    return cleaned[:30] or None


def _tidy_lender(raw) -> str | None:
    if not isinstance(raw, str):
        return None
    return raw.strip()[:80] or None


def from_notice(client, data: bytes, mime: str = "image/png") -> dict:
    """Extract notice fields and drop any number not present in the returned notice text."""
    ext = check_image(data, mime)
    raw = client.read_notice(data, f"notice.{ext}", mime.split(";")[0].strip().lower(), NOTICE_SCHEMA)
    fields = raw.get("fields") if isinstance(raw, dict) else None
    if not isinstance(fields, dict):
        fields = {}
    text = fields.get("text") if isinstance(fields.get("text"), str) else ""
    out = _checked(fields, text)
    return out | {"lines": _lines(out, text), "check": _doubts(out, text)}


# the words a notice prints beside each figure, to tell two equal figures apart
BESIDE = {
    "gold_value": r"value|worth|gold",
    "owed": r"owed|owing|outstanding|balance|loan amount|total due",
    "demand": r"pay|paid|remit|deposit|now",
    "deadline_days": r"within|pay|days",
    "limit": r"limit|ltv|loan.to.value",
}
FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?(?:\s*%|\s+(?:(?:working|business|calendar)\s+)?days)?", re.IGNORECASE)
DAYS = re.compile(r"(\d+)\s+((?:working|business)\s+)?days", re.IGNORECASE)
DATE = re.compile(r"\b\d{1,2}(?:[/.-]\d{1,2}[/.-]|(?:st|nd|rd|th)?\s+[A-Za-z]{3,9},?\s+)\d{2,4}\b")


def _lines(out: dict, text: str) -> dict:
    """The few words of the notice that each figure was read from, so a visitor can find it on the paper."""
    places, end = [], 0
    for m in FIGURE.finditer(text):
        before = re.split(r"[.;:|\n]\s", text[end:m.start()])[-1].split()[-7:]
        starts = [n for n, w in enumerate(before) if w[0].isupper() and not re.match(r"(?:Rs|INR)\b", w)]
        places.append((int(re.match(r"[\d,]+", m[0])[0].replace(",", "")), " ".join([*before[starts[-1] if starts else 0:], m[0]])))
        end = m.end()
    lines = {}
    for name, beside in BESIDE.items():
        found = [line for number, line in places if number == out[name] and out[name] is not None]
        if found:
            lines[name] = max(found, key=lambda line: len(re.findall(beside, line, re.IGNORECASE)))
    return lines


def _doubts(out: dict, text: str) -> dict:
    """Why a visitor should look at a box again. Never changes a figure."""
    doubts = {}
    if out["demand"] and out["owed"] is None:
        doubts["owed"] = "The notice asks for a payment but does not say what you still owe. Ask the lender for the full amount."
    elif out["demand"] and out["owed"] == out["demand"] and heard_numbers(text).count(out["owed"]) < 2:
        doubts["owed"] = "This may be only the payment asked for, and not all you owe. Ask the lender for the full amount."
    days = DAYS.findall(text)
    counts, dates = list(dict.fromkeys(n for n, _ in days)), list(dict.fromkeys(DATE.findall(text)))
    if len(counts) > 1:
        doubts["deadline_days"] = f"The notice gives more than one number of days: {' and '.join(counts)}. Check which one is for paying."
    elif out["deadline_days"] is None and len(dates) > 1:
        doubts["deadline_days"] = f"The notice gives dates: {' and '.join(dates)}. Count the working days left until the last day to pay."
    elif out["deadline_days"] is not None and days and not days[0][1]:
        doubts["deadline_days"] = "The notice does not say working days. Leave out Sundays and bank holidays when you count."
    slipped = odd(out["gold_value"], out["owed"], out["demand"])
    if slipped:
        doubts.setdefault(slipped, "This looks out of line with the other figures. Check the number of zeros against the paper.")
    return doubts


def from_voice(client, audio: bytes, seconds: float, mime: str) -> dict:
    """One loan described aloud. Raises NoLoan if the words hold none of its details."""
    said = client.dictate(audio, seconds, mime, LOAN_RULES)
    if said.get("degraded"):  # a number the speaker took back would still be in the text
        raise ValueError("Dictate did not tidy the words")
    written = re.search(r"\{.*\}", said["output"] or "", re.DOTALL)
    try:
        fields = json.loads(written[0]) if written else {}
    except ValueError:
        fields = {}
    out = _checked(fields, said["text"]) | {"lender": None, "demand": None}
    if not any(v is not None for v in out.values()):
        raise NoLoan
    return out | {"heard": said["text"]}


def _checked(fields: dict, text: str) -> dict:
    seen = set(heard_numbers(text))
    out = {
        "lender": _tidy_lender(fields.get("lender")),
        "jewel": _tidy_jewel(fields.get("jewel")),
    }
    for name, (lo, hi) in RANGES.items():
        val = _int_value(fields.get(name))
        if val is None or not (lo <= val <= hi) or val not in seen:
            out[name] = None
        else:
            out[name] = val
    return out
