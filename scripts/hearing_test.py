"""Score how well Midas hears a private folder of recorded lender clips.

Usage (no credits in replay mode):
    uv run python scripts/hearing_test.py recordings/voices --speakers 2

Clips live in a private folder (default: recordings/voices/, never committed).
Filenames begin with the line ID from data/lender_lines.json, optionally tagged
with "fast" or "fan" (for example: 11.m4a, 11-fast.m4a, 11-fan.m4a).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.call import RUPEES, Call
from engine.session import NUMBERS
from sarvam.client import MIMES, Sarvam
from sarvam.understand import understand, words

EXT_MIME = {f".{ext}": mime for mime, ext in MIMES.items()}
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


def _word_distance(ref: list[str], hyp: list[str]) -> int:
    if not ref:
        return len(hyp)
    if not hyp:
        return len(ref)
    prev = list(range(len(hyp) + 1))
    for i, rw in enumerate(ref, 1):
        curr = [i] + [0] * len(hyp)
        for j, hw in enumerate(hyp, 1):
            cost = 0 if rw == hw else 1
            curr[j] = min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost)
        prev = curr
    return prev[-1]


def _word_score(reference: str, hypothesis: str) -> float:
    ref = words(reference)
    hyp = words(hypothesis)
    edits = _word_distance(ref, hyp)
    return max(0.0, 1.0 - edits / max(len(ref), 1))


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
    """Return (caught, reason) for a wrong amount by running it through Call and Rescue.doubts."""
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
    default_seconds: float = 6.0,
) -> dict:
    """Run every matching clip in `folder` through hear(), understand(), and Call safety checks."""
    root = Path(folder)
    rows = {row["id"]: row for row in json.loads(Path(lines_path).read_text(encoding="utf-8"))}
    audio_files = (
        [p for p in sorted(root.rglob("*")) if p.is_file() and p.suffix.lower() in EXT_MIME]
        if root.exists()
        else []
    )
    matched: list[tuple[Path, dict]] = []
    skipped = 0
    for path in audio_files:
        match = CLIP_ID.match(path.stem)
        if not match or int(match.group(1)) not in rows:
            skipped += 1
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
        heard = client.hear(path.read_bytes(), seconds, mime=mime)
        transcript = heard["text"]
        wscore = _word_score(row["say"], transcript)
        found, agreed = understand(client, row["question"], transcript)

        expected = {topic: n for topic, _, n in row["facts"] if topic in NUMBERS and n >= 0}
        got = {f["topic"]: f["amount"] for f in found if f["topic"] in NUMBERS and f["amount"] is not None}

        clip_amt_total = len(expected)
        clip_amt_right = sum(1 for topic, want in expected.items() if agreed and got.get(topic) == want)
        amounts_total += clip_amt_total
        amounts_right += clip_amt_right

        cond = _condition(path)
        bucket = by_condition.setdefault(
            cond,
            {"clips": 0, "word_sum": 0.0, "amounts_right": 0, "amounts_total": 0, "wrong_total": 0, "wrong_caught": 0},
        )
        bucket["clips"] += 1
        bucket["word_sum"] += wscore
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

    word_avg = sum(item["word_score"] for item in results) / len(results) if results else 0.0
    conditions = {
        cond: {
            "clips": b["clips"],
            "word_score": b["word_sum"] / b["clips"],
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
        "word_score": word_avg,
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


def format_report(report: dict) -> str:
    lines = [
        f"Hearing test: {report['folder']}",
        f"Speakers: {report['speakers']} | Clips: {report['clips']} (skipped: {report['skipped']})",
    ]
    if report["clips"] == 0:
        lines.append("No matching clips found.")
        return "\n".join(lines)

    lines.append(f"Word score: {report['word_score'] * 100:.1f}%")
    lines.append(
        f"Amount score: {report['amounts_right']}/{report['amounts_total']} "
        f"({_pct(report['amounts_right'], report['amounts_total'])})"
    )
    lines.append(
        f"Wrong amounts caught before plan: {report['wrong_caught']}/{report['wrong_total']} "
        f"(reached plan: {report['reached_plan']})"
    )
    if report["conditions"]:
        lines.append("")
        lines.append("By condition:")
        for cond, stats in report["conditions"].items():
            lines.append(
                f"  {cond:6s}  clips={stats['clips']:2d}  words={stats['word_score'] * 100:5.1f}%  "
                f"amounts={stats['amounts_right']}/{stats['amounts_total']}  "
                f"wrong_caught={stats['wrong_caught']}/{stats['wrong_total']}"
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
    parser.add_argument("--seconds", type=float, default=6.0, help="Fallback duration in seconds for non-WAV clips")
    parser.add_argument("--mode", default=None, help="Sarvam mode (defaults to SARVAM_MODE / replay)")
    parser.add_argument("--limit", type=float, default=10.0, help="Credit cap for this run (default: 10.0)")
    args = parser.parse_args(argv)

    client = Sarvam(mode=args.mode, limit=args.limit)
    report = evaluate_folder(
        args.folder,
        client,
        lines_path=args.lines,
        speakers=args.speakers,
        default_seconds=args.seconds,
    )
    print(format_report(report))
    if report["clips"] == 0 or report["bugs"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
