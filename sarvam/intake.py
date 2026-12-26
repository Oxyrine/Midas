"""Reads a lender's notice, or one loan described aloud, into loan fields for the visitor to check before anything is planned.

Every number from Document AI or Dictate is kept only if it also appears in the words they returned.
Missing or unsupported fields stay None so the visitor sees an empty box, never a guessed number.
"""
import json
import re

from engine.session import heard_numbers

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
    return _checked(fields, fields.get("text") if isinstance(fields.get("text"), str) else "")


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
