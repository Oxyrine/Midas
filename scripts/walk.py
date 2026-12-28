"""Play the whole typed demo against a running Midas and check every figure and every letter. Standard library only.

    python scripts/walk.py http://127.0.0.1:8000
    python scripts/walk.py http://127.0.0.1:8000 --sound    (also every spoken line)

The lines are the example answers, which are read from saved answers even in live mode, so a run costs nothing and does not show
that Sarvam is up. In live mode --sound buys each line that has no saved sound yet: scripts/warm_audio.py lists them with their price.
"""
import json
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

BASE = sys.argv[1].rstrip("/")
LINES = json.loads((Path(__file__).parent.parent / "data/lines.json").read_text(encoding="utf-8"))
slow, sounds = [], {}


def send(path, **body):
    data = json.dumps(body).encode()
    began = time.perf_counter()
    ask = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json", "User-Agent": "midas-walk"})
    with urllib.request.urlopen(ask, timeout=120) as r:
        page = json.load(r)
    slow.append((round(time.perf_counter() - began, 2), path.rsplit("/", 1)[-1][:12]))
    sounds.update({x["audio"]: x["text"] for x in page.get("say", [])})
    return page


def move(page, path, **body):
    return send(f"/api/sessions/{page['id']}/{path}", turn_id=uuid.uuid4().hex, step=page["step"], **body)


def play(start, lines):
    """The lenders say these lines; everyone else says yes. Returns the page at the end."""
    page, lines = send("/api/sessions", start=start), list(lines)
    if page["phase"] == "start":
        page = move(page, "go")
    while True:
        phase = page["phase"]
        if phase == "readback":
            page = move(page, "text", text="Haan")
        elif phase == "accept":
            page = move(page, "facts/" + page["waiting"][0]["id"], accept=True)
        elif phase == "pause":
            page = move(page, "text", text="சரி")
        elif phase == "lender" and lines:
            page = move(page, "text", text=lines.pop(0)["say"])
            assert not page["fallback"], page["log"][-1]
        else:
            return page


def letters(page):
    """Open every letter this page offers, then confirm them in turn. Returns [(lender, kind)] and the last status."""
    for x in page["letters"]:
        letter = send(f"/api/sessions/{page['id']}/letter", loan=x["loan"])
        assert letter["translated"] and "[Loan number]" in letter["english"], letter
    offered = [(x["loan"], x["kind"]) for x in page["letters"]]
    while todo := [x for x in page["letters"] if x["next_topic"]]:
        page = move(page, "written", loan=todo[0]["loan"], what=todo[0]["next_topic"],
                    **({"condition_result": "met"} if todo[0]["condition_required"] else {}))
    return offered, page["status"]


def silent():
    """The lines that have no sound: what Midas said on this run, and every example answer."""
    lines = sounds | {f"/audio/{group}-{i}.mp3": x["say"] for group in ("demo", "judge") for i, x in enumerate(LINES[group])}
    lost = []
    for url, text in lines.items():
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + (url or "/none"), headers={"User-Agent": "midas-walk"}), timeout=60) as r:
                ok = r.headers["Content-Type"] == "audio/mpeg" and len(r.read()) > 1_000
        except urllib.error.HTTPError:
            ok = False
        lost += [] if ok else [text]
    return lost, len(lines)


with urllib.request.urlopen(BASE + "/", timeout=120) as r:
    assert b"Midas" in r.read() and "default-src 'self'" in r.headers["Content-Security-Policy"]
demo = play("meena", LINES["demo"])
judge = {x["say"]: play("judge", [x]) for x in LINES["judge"]}
ends = {k: page["plan"]["cash_now"] for k, page in ({"demo": demo} | judge).items()}
print(json.dumps(ends, ensure_ascii=False, indent=1))
print("slowest replies, in seconds:", sorted(slow, reverse=True)[:6], "of", len(slow))
assert list(ends.values()) == [9_499, 10_999, 20_400, 20_400], ends

written = letters(demo)
assert written == ([("A", "plan"), ("B", "plan"), ("C", "plan")], "ready_to_start"), written
refused = letters(judge[LINES["judge"][1]["say"]])
assert ("B", "more_time") in refused[0] and refused[1] != "ready_to_start", refused
print("letters open, and the demo reaches ready to start; after a refusal:", refused)

if "--sound" in sys.argv:
    lost, total = silent()
    print(f"{total - len(lost)} of {total} spoken lines have sound")
    assert not lost, lost
