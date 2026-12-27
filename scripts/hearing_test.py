"""Score how well Midas hears a private folder of recorded lender clips.

What is not heard yet, and its price (free):  uv run python -X utf8 scripts/hearing_test.py
Hear it (say the price and ask first):        uv run --env-file .env python -X utf8 scripts/hearing_test.py --mode record --speakers 2
A clip already heard is not paid for again, so run it again if some clips did not finish.
Publish the report of the last record run. Each start may spend --limit, and CREDIT_LIMIT stops them all.

Clips live in a private folder (default: recordings/voices/, never committed).
Filenames begin with the line ID from data/lender_lines.json, optionally tagged
with "fast" or "fan" (for example: 11.m4a, 11-fast.m4a, 11-fan.m4a).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
import wave
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.call import RUPEES, Call
from engine.session import NUMBERS, SCALES, TENS, UNITS
from sarvam.client import MIMES, PRICE, Sarvam
from sarvam.understand import DAYS, understand, words

EXT_MIME = {f".{ext}": mime for mime, ext in MIMES.items()} | {".opus": "audio/ogg"}  # WhatsApp's voice notes
READING = 0.04  # credits to understand one clip: 105B, sometimes twice, and Prism
# Left out of the word score: Saaras writes "twenty thousand" as 20,000, and the amount score already covers it
NUMBER_WORDS = {*UNITS, *TENS, *SCALES, *DAYS, *words(
    "bees बीस sau सौ हज़ार हजार लाख இருபதாயிரத்து நானூறு rupees rupaye रुपये रुपए रुपया ரூபாய் ருபீஸ்")}
STOPPED = {"disagreed": "not used, because the reply was unclear", "doubts": "Midas doubted it", "readback": "read back to the lender",
           "confirm": "days, which only Meena sees", "out_of_range": "impossible, so dropped"}
CLIP_ID = re.compile(r"^(\d+)")
LOAN_FOR = {
    "frees": "C",
    "payoff": "C",
    "release_fee": "C",
    "release_days": "C",
    "joins": "A",
    "takes": "A",
    "join_fee": "A",
    "intake_days": "A",
}


def _sound(word: str) -> str:
    """The consonants of a word in Roman, Hindi or Tamil letters, so that "checking ke baad" and "checking के बाद" compare.

    Vowels are left out: everyone spells them differently in Roman letters."""
    out = ""
    for c in word:
        name = unicodedata.name(c, "")
        if name.startswith(("DEVANAGARI", "TAMIL")):
            letter = name.rsplit(" ", 1)[-1].lower()
            out += letter if " LETTER " in name else "n" if letter in ("anusvara", "candrabindu") else ""
        else:
            out += "k" if c == "c" and "ch" not in word else c
    out = out.replace("ph", "f").replace("ch", "c")
    out = re.sub(r"(?<!^)h|[aeiouy]", "", out.translate(str.maketrans("gqdbzjw", "kktpssv")))
    return re.sub(r"(.)\1+", r"\1", out) or "-"


def _same(a: str, b: str) -> bool:
    return a == b or (a.isascii() != b.isascii() and _sound(a) == _sound(b))


def _word_distance(ref: list[str], hyp: list[str]) -> int:
    if not ref:
        return len(hyp)
    if not hyp:
        return len(ref)
    prev = list(range(len(hyp) + 1))
    for i, rw in enumerate(ref, 1):
        curr = [i] + [0] * len(hyp)
        for j, hw in enumerate(hyp, 1):
            cost = 0 if _same(rw, hw) else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def _word_score(reference: str, hypothesis: str) -> float | None:
    """The share of words heard, or None for a line that is only a number."""
    ref, hyp = ([w for w in words(text) if w not in NUMBER_WORDS and not w.isdigit()] for text in (reference, hypothesis))
    return max(0.0, 1.0 - _word_distance(ref, hyp) / len(ref)) if ref else None


def _average(scores: list) -> float | None:
    scores = [x for x in scores if x is not None]
    return sum(scores) / len(scores) if scores else None


def _condition(path: Path) -> str:
    stem = path.stem.lower()
    if "fast" in stem:
        return "fast"
    if "fan" in stem:
        return "fan"
    return "normal"


def _clip_seconds(path: Path, default_seconds: float) -> float:
    seconds = default_seconds
    if path.suffix.lower() == ".wav":
        try:
            with wave.open(str(path), "rb") as wav:
                rate = wav.getframerate()
                if rate > 0:
                    seconds = wav.getnframes() / rate
        except (OSError, wave.Error):
            seconds = default_seconds
    return min(29.0, max(0.3, seconds))


def _check_wrong_amount(row: dict, transcript: str, found: list[dict], agreed: bool, topic: str, amount: int) -> tuple[bool, str]:
    """(kept out of the plan, what stopped it). Nothing enters a plan unheard, so the second is what tells how good the defence is:
    a doubt needs nobody, a read-back needs the lender to say no, and days are only shown to Meena."""
    if not agreed:
        return True, "disagreed"
    loan_id = LOAN_FOR.get(row["question"], "C")
    call = Call("meena")
    call.phase = "lender"
    call.loan = loan_id
    call.topic = row["question"]
    call.lender_says(transcript, found, typed=False)

    if (loan_id, topic) in call.rescue.known and call.rescue.loans[loan_id][topic] == amount:
        return False, "reached_plan"

    fact_item = next((f for f in found if f["topic"] == topic and f["amount"] == amount), {"topic": topic, "amount": amount})
    if call.rescue.doubts(loan_id, fact_item, transcript):
        return True, "doubts"
    waiting = next((w for w in call.waiting if w["loan"] == loan_id and w["topic"] == topic), None)
    if waiting is not None:
        if topic in RUPEES and not waiting["read"]:
            return True, "readback"
        return True, "confirm"
    return True, "out_of_range"


def _infer_speakers(root: Path, clips: list[Path], speakers: int | None) -> int:
    if speakers is not None:
        return speakers
    subdirs = {clip.relative_to(root).parts[0] for clip in clips if len(clip.relative_to(root).parts) > 1}
    return len(subdirs) if subdirs else 1


def evaluate_folder(
    folder: str | Path,
    client,
    lines_path: str | Path = Path("data/lender_lines.json"),
    speakers: int | None = None,
    default_seconds: float = 10.0,
) -> dict:
    """Run every matching clip in `folder` through hear(), understand(), and Call safety checks."""
    root = Path(folder)
    rows = {row["id"]: row for row in json.loads(Path(lines_path).read_text(encoding="utf-8"))}
    audio_files = (
        [p for p in sorted(root.rglob("*")) if p.is_file()]
        if root.exists()
        else []
    )
    matched: list[tuple[Path, dict]] = []
    skipped: list[str] = []
    unfinished: list[dict] = []
    for path in audio_files:
        match = CLIP_ID.match(path.stem)
        if not match or int(match.group(1)) not in rows or path.suffix.lower() not in EXT_MIME:
            skipped.append(path.name)
            continue
        matched.append((path, rows[int(match.group(1))]))

    results = []
    by_condition: dict[str, dict] = {}
    amounts_total = 0
    amounts_right = 0
    wrong_total = 0
    wrong_caught = 0
    reached_plan = 0
    bugs: list[dict] = []

    for path, row in matched:
        mime = EXT_MIME[path.suffix.lower()]
        seconds = _clip_seconds(path, default_seconds)
        cost = seconds / 60 * PRICE["stt_min"] + READING
        try:
            transcript = client.hear(path.read_bytes(), seconds, mime=mime)["text"]
            cost = READING
            try:
                found, agreed = understand(client, row["question"], transcript)
            except ValueError:  # a reply nobody can use. In the app the answer buttons open, so here it is a miss
                found, agreed = [], False
        except Exception as e:  # noqa: BLE001 - one slow or unpaid clip must not lose the report on the others
            unfinished.append({"clip": path.name, "why": type(e).__name__, "cost": cost})
            continue
        wscore = _word_score(row["say"], transcript)

        expected = {topic: n for topic, _, n in row["facts"] if topic in NUMBERS and n >= 0}
        got = {f["topic"]: f["amount"] for f in found if f["topic"] in NUMBERS and f["amount"] is not None}

        clip_amt_total = len(expected)
        clip_amt_right = sum(1 for topic, want in expected.items() if agreed and got.get(topic) == want)
        amounts_total += clip_amt_total
        amounts_right += clip_amt_right

        cond = _condition(path)
        bucket = by_condition.setdefault(
            cond,
            {"clips": 0, "words": [], "amounts_right": 0, "amounts_total": 0, "wrong_total": 0, "wrong_caught": 0},
        )
        bucket["clips"] += 1
        bucket["words"].append(wscore)
        bucket["amounts_right"] += clip_amt_right
        bucket["amounts_total"] += clip_amt_total

        wrong_items = []
        for topic, amount in got.items():
            if expected.get(topic) == amount:
                continue
            wrong_total += 1
            bucket["wrong_total"] += 1
            caught, reason = _check_wrong_amount(row, transcript, found, agreed, topic, amount)
            wrong_items.append({"topic": topic, "expected": expected.get(topic), "got": amount, "caught": caught, "reason": reason})
            if caught:
                wrong_caught += 1
                bucket["wrong_caught"] += 1
            else:
                reached_plan += 1
                bugs.append(
                    {
                        "clip": str(path.name),
                        "line_id": row["id"],
                        "topic": topic,
                        "expected": expected.get(topic),
                        "got": amount,
                        "reason": reason,
                    }
                )

        results.append(
            {
                "clip": str(path.name),
                "line_id": row["id"],
                "condition": cond,
                "word_score": wscore,
                "agreed": agreed,
                "amounts_right": clip_amt_right,
                "amounts_total": clip_amt_total,
                "wrong": wrong_items,
            }
        )

    conditions = {
        cond: {
            "clips": b["clips"],
            "word_score": _average(b["words"]),
            "amounts_right": b["amounts_right"],
            "amounts_total": b["amounts_total"],
            "wrong_caught": b["wrong_caught"],
            "wrong_total": b["wrong_total"],
        }
        for cond, b in sorted(by_condition.items())
    }
    return {
        "folder": str(root),
        "speakers": _infer_speakers(root, [p for p, _ in matched], speakers),
        "clips": len(results),
        "skipped": skipped,
        "word_score": _average([item["word_score"] for item in results]),
        "unfinished": unfinished,
        "amounts_right": amounts_right,
        "amounts_total": amounts_total,
        "wrong_total": wrong_total,
        "wrong_caught": wrong_caught,
        "reached_plan": reached_plan,
        "bugs": bugs,
        "conditions": conditions,
        "results": results,
    }


def _pct(num: float, den: float) -> str:
    return "n/a" if den <= 0 else f"{100.0 * num / den:.1f}%"


def _share(score: float | None) -> str:
    return "n/a" if score is None else f"{score * 100:.1f}%"


def format_report(report: dict) -> str:
    lines = [
        f"Hearing test: {report['folder']}",
        f"Speakers: {report['speakers']} | Clips: {report['clips']} (skipped: {len(report['skipped'])})",
    ]
    if report["skipped"]:
        lines.append(f"Skipped, because the name has no line number or the type is unknown: {', '.join(report['skipped'])}")
    if left := report["unfinished"]:
        lines.append(f"NOT FINISHED, {len(left)} clips, about {sum(x['cost'] for x in left):.1f} credits to finish: "
                     + ", ".join(f"{x['clip']} ({x['why']})" for x in left))
    if report["clips"] == 0:
        lines.append("No clip has been scored." if left else "No matching clips found.")
        return "\n".join(lines)

    lines.append(f"Word score: {_share(report['word_score'])} (without numbers; across scripts, consonants only)")
    lines.append(
        f"Amount score: {report['amounts_right']}/{report['amounts_total']} "
        f"({_pct(report['amounts_right'], report['amounts_total'])})"
    )
    lines.append(f"Wrong amounts: {report['wrong_total']} (reached plan: {report['reached_plan']})")
    stopped = Counter(w["reason"] for item in report["results"] for w in item["wrong"] if w["caught"])
    lines += [f"  {n} {STOPPED[reason]}" for reason, n in stopped.items()]
    if report["conditions"]:
        lines.append("")
        lines.append("By condition:")
        for cond, stats in report["conditions"].items():
            lines.append(
                f"  {cond:6s}  clips={stats['clips']:2d}  words={_share(stats['word_score']):>6s}  "
                f"amounts={stats['amounts_right']}/{stats['amounts_total']}  "
                f"wrong={stats['wrong_total']}"
            )
    if report["bugs"]:
        lines.append("")
        lines.append("BUG - wrong amounts reached the plan:")
        for bug in report["bugs"]:
            lines.append(
                f"  {bug['clip']} (line {bug['line_id']}): {bug['topic']} got={bug['got']} expected={bug['expected']}"
            )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Measure how well Midas hears recorded lender clips.")
    parser.add_argument("folder", nargs="?", default="recordings/voices", help="Private folder of clips (never committed)")
    parser.add_argument("--lines", default="data/lender_lines.json", help="Path to lender_lines.json")
    parser.add_argument("--speakers", type=int, default=None, help="Number of speakers (default: infer from subfolders or 1)")
    parser.add_argument("--seconds", type=float, default=10.0, help="Seconds to charge for a clip that is not WAV")
    parser.add_argument("--mode", default=None, help="Sarvam mode (defaults to SARVAM_MODE / replay)")
    parser.add_argument("--limit", type=float, default=10.0, help="Credit cap for this run (default: 10.0)")
    args = parser.parse_args(argv)

    client = Sarvam(mode=args.mode)
    client.limit = min(client.limit, client.spent() + args.limit)  # the ledger also holds everything spent before
    report = evaluate_folder(
        args.folder,
        client,
        lines_path=args.lines,
        speakers=args.speakers,
        default_seconds=args.seconds,
    )
    print(format_report(report))
    if report["clips"] == 0 or report["bugs"] or report["unfinished"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
