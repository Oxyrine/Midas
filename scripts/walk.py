"""Play the whole typed demo against a running Midas and check every figure. Standard library only.

    python scripts/walk.py http://127.0.0.1:8000

On a site in live mode with a key, each lender line is a real Sarvam call: about 0.4 credits a run.
"""
import json
import sys
import time
import urllib.request
import uuid
from pathlib import Path

BASE = sys.argv[1].rstrip("/")
LINES = json.loads((Path(__file__).parent.parent / "data/lines.json").read_text(encoding="utf-8"))
slow = []


def send(path, **body):
    data = json.dumps(body).encode()
    began = time.perf_counter()
    ask = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json", "User-Agent": "midas-walk"})
    with urllib.request.urlopen(ask, timeout=120) as r:
        page = json.load(r)
    slow.append((round(time.perf_counter() - began, 2), path.rsplit("/", 1)[-1][:12]))
    return page


def play(start, lines):
    """The lenders say these lines; everyone else says yes. Returns the cash needed at the end."""
    page, lines = send("/api/sessions", start=start), list(lines)

    def move(path, **body):
        return send(f"/api/sessions/{page['id']}/{path}", turn_id=uuid.uuid4().hex, step=page["step"], **body)

    if page["phase"] == "start":
        page = move("go")
    while True:
        phase = page["phase"]
        if phase == "readback":
            page = move("text", text="Haan")
        elif phase == "accept":
            page = move("facts/" + page["waiting"][0]["id"], accept=True)
        elif phase == "pause":
            page = move("text", text="சரி")
        elif phase == "lender" and lines:
            page = move("text", text=lines.pop(0)["say"])
            assert not page["fallback"], page["log"][-1]
        else:
            return page["plan"]["cash_now"]


with urllib.request.urlopen(BASE + "/", timeout=120) as r:
    assert b"Midas" in r.read() and "default-src 'self'" in r.headers["Content-Security-Policy"]
ends = {"demo": play("meena", LINES["demo"])} | {x["say"]: play("judge", [x]) for x in LINES["judge"]}
print(json.dumps(ends, ensure_ascii=False, indent=1))
print("slowest replies, in seconds:", sorted(slow, reverse=True)[:6], "of", len(slow))
assert list(ends.values()) == [9_499, 10_999, 20_400, 20_400], ends
