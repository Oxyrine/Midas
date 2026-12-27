"""Words the page may never show, whoever edits it next."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PAGE = [WEB / "index.html", WEB / "404.html", WEB / "privacy/index.html"] + [
    p for folder in ("src", "public") for p in (ROOT / "web" / folder).rglob("*") if p.suffix in {".ts", ".tsx", ".html", ".txt"}]


@pytest.mark.parametrize("path", PAGE, ids=lambda p: p.name)
def test_page_makes_no_promises(path):
    assert not re.search(r"\b(safe|safely|approved|guaranteed?)\b", path.read_text(encoding="utf-8"), re.IGNORECASE)


def test_page_says_it_is_simulated():
    says = "Lenders are simulated in this version."
    parts = [WEB / "src/App.tsx", *(WEB / f"src/components/{name}.tsx" for name in ("Opening", "About"))]  # each has its own footer or note
    assert len(PAGE) > 8 and all(says in p.read_text(encoding="utf-8") for p in parts)
    assert "not financial advice" in parts[0].read_text(encoding="utf-8")
