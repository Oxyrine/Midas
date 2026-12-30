"""The numbers in docs/evaluation.md are the ones the scripts give today."""
import json
from pathlib import Path

import pytest

from engine.planner import demo, plan
from sarvam.client import NotRecorded, Sarvam
from scripts import baseline, notices, score, speech, ten_languages

DOC = Path("docs/evaluation.md").read_text(encoding="utf-8")


def test_what_sarvam_adds_is_as_written():
    out, _ = score.score()
    for table in "\n".join(score.report(out)).split("\n\n"):
        assert table in DOC
    assert out["Midas"]["all"]["wrong yes"] == 0
    assert all(not taken for taken in score.casual()[1].values())


def test_the_comparison_of_methods_is_as_written():
    assert "\n".join(baseline.report(baseline.compare())) in DOC


def test_the_simple_methods_on_the_sample_family():
    """Worked out by hand: 22,500 and 9,000 to pay alone, or one bangle to the necklace loan and 9,000 on the chain."""
    assert baseline.alone(demo(), 40_000)["cash"] == 31_500
    assert baseline.alone(demo(), 25_000)["unfixed"] == ("B",)  # the must-keep necklace comes first
    shared = baseline.share(demo(), 25_000)
    assert shared["cash"] == 9_000 and shared["moves"] == [("bangle1", "C", "A")]


def test_a_plan_breaks_only_below_its_lowest_value(monkeypatch):
    p = plan(demo(), 25_000, free=True)  # ₹1,50,000 owed on ₹1,50,000 of gold needs a bangle worth ₹26,471, so 11% less will do
    for gone, broken in ((11, False), (12, True)):
        monkeypatch.setattr(baseline, "GONE", gone)
        assert baseline.breaks(demo(), p) is broken


def test_the_made_up_notices():
    assert all((notices.FOLDER / f"{name}.png").exists() for name in notices.NOTICES)
    try:
        rows = notices.score()
    except NotRecorded:
        pytest.skip("the readings are not bought yet")
    assert "\n".join(notices.report(rows)) in DOC


def test_the_speech_scores_are_as_written():
    for scores in (speech.RESULTS, speech.WITHOUT):
        results = json.loads(scores.read_text(encoding="utf-8"))
        assert "\n".join(speech.report(results, Sarvam(speech.ROOT / "recordings", mode="replay"))) in DOC


def test_the_eight_newer_languages_are_as_written(capsys):
    ten_languages.main("replies")
    rows = [line for line in capsys.readouterr().out.splitlines() if line.startswith("|")]
    assert len(rows) == 18 and "\n".join(rows) in DOC
    assert all(row.split("|")[4:6] == [" 0 ", " 0 "] for row in rows[2:])  # no wrong yes, no lost condition: or its speech and typing go off
