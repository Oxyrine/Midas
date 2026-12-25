import ast
import re
import subprocess
from pathlib import Path

import pytest

from engine import planner, session
from engine.planner import demo, loan
from engine.session import Rescue, fact, until_c_answers

ROOT = Path(__file__).parent.parent


@pytest.mark.parametrize("module", [planner, session])
def test_supplied_tests(module):
    module.tests()


def test_no_then_yes():
    r = until_c_answers()
    r.hear("C", [fact("frees", "no")])
    r.hear("C", [fact("frees", "yes")])
    assert r.said["C", "frees"] == "no" and r.screen()["cash_now"] == 20_400
    r.hear("C", [fact("frees", "yes", written=True)])
    assert r.said["C", "frees"] == "yes"


def test_same_jewel_name():
    ring = {"ring": (30_000, False)}
    r = Rescue({"A": loan(10_000, ring), "B": loan(28_000, ring)}, 25_000)
    assert [list(l["items"]) for l in r.loans.values()] == [["ring"], ["ring (B)"]]
    r.hear("A", [fact("joins", "yes")])
    assert r.screen()["unfixed"] == ()


@pytest.mark.parametrize("said, amount, doubted", [
    ("One bangle is fine, fee paanch sau", 500, False),
    ("One bangle is fine, four ninety-nine", 499, False),
    ("One bangle is fine, four ninety", 499, True),  # a misheard fee must still be caught
    ("One bangle is fine, 490", 499, True),
])
def test_doubts(said, amount, doubted):
    r = until_c_answers()
    assert bool(r.hear("C", [fact("release_fee", amount=amount)], said)) is doubted
    assert (("C", "release_fee") in r.known) is not doubted


def test_join_fee_is_asked():
    r = Rescue(demo(), 25_000)
    r.hear("A", [fact("joins", "yes")])
    assert r.next()[:3] == ("get_detail", "A", "join_fee")


def test_engine_is_isolated():
    for path in (ROOT / "engine").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            assert not {n.split(".")[0] for n in names} & {"sarvam", "sarvamai", "api"}, path


KEY = re.compile(r"SARVAM_API_KEY[ \t]*[=:][ \t]*[\"']?[\w-]{8,}|\bsk_\w{12,}")


def test_no_key_in_repo():
    assert KEY.search("SARVAM_API_KEY=" + "a1b2c3d4e5") and not KEY.search("SARVAM_API_KEY=\nSARVAM_MODE=replay")
    # tracked files, and new ones that the next commit would pick up
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
                         cwd=ROOT, capture_output=True, check=True).stdout
    names = [n for n in out.decode().split("\0") if n]
    assert names and ".env" not in names
    found = [n for n in names if (ROOT / n).is_file() and KEY.search((ROOT / n).read_text(encoding="utf-8", errors="ignore"))]
    assert not found


def test_negative_amount_is_doubted():
    r = until_c_answers()
    assert r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=-500)])
    assert ("C", "release_fee") not in r.known and r.loans["C"]["release_fee"] == 0
    assert r.doubts("C", fact("release_days", amount=-1))


def agreed():
    r = until_c_answers()
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499)])
    r.written |= planner.needs(r.best(), r.loans)
    assert r.status() == "ready_to_start"
    return r


@pytest.mark.parametrize("change", [fact("release_fee", amount=1_999), fact("frees", "no")])
def test_change_cancels_that_lenders_written_yes(change):
    r = agreed()
    others = {w for w in r.written if w[1] != "C"}
    r.hear("C", [change])
    assert r.status() != "ready_to_start" and r.written == others


def test_repeating_the_same_terms_keeps_the_written_yes():
    r = agreed()
    r.hear("C", [fact("frees", "yes"), fact("release_fee", amount=499)])
    assert r.status() == "ready_to_start"
