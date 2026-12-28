"""Twelve made-up lender notices, and how well Midas reads them.

Draw them again:            uv run --group browser python -X utf8 scripts/notices.py draw
Score the saved readings:   uv run python -X utf8 scripts/notices.py
Buy the readings (1 credit a notice, 12 in all: ask first):
                            SARVAM_MODE=record uv run --env-file .env python -X utf8 scripts/notices.py

Each expected figure was written down before any notice was read. A figure is right, left empty (the visitor types it) or
wrong (the visitor has to spot it). Every lender, person and amount is made up."""
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sarvam.client import NotRecorded, Sarvam
from sarvam.intake import from_notice

FOLDER = ROOT / "data/notices"
FIELDS = ("gold_value", "owed", "demand", "deadline_days", "limit")


def table(*rows):
    return "<table>" + "".join(f"<tr><td>{a}<td><b>{b}</b>" for a, b in rows) + "</table>"


# name: (what is hard about it, lender, the body, what the figures are, the boxes that must say "Needs review", css)
NOTICES = {
    "plain": ("nothing", "Lender D Gold Finance", table(
        ("Gold pledged", "One gold chain"), ("Value of gold today", "Rs 84,000"), ("Balance on the loan", "Rs 79,000"),
        ("Permitted limit", "85%"), ("Please pay", "Rs 7,600"), ("Time allowed", "10 working days")),
        (84_000, 79_000, 7_600, 10, 85), (), ""),
    "letter": ("running text, no table", "Lender E Jewel Loans",
        ("<p>Dear customer,<p>We hold one gold bracelet for your loan. At today's rate it is worth Rs 1,20,000. You owe us Rs 1,11,000 "
        "in all, which is above the limit of 85% of its value. Kindly pay Rs 9,000 within 12 working days to bring the loan back within the limit."),
        (120_000, 111_000, 9_000, 12, 85), (), ""),
    "no_balance": ("asks for a payment and never says what is owed", "Lender F Finance", table(
        ("Article", "Gold necklace"), ("Pay immediately", "Rs 18,500"), ("Last day", "within 7 working days")),
        (None, None, 18_500, 7, None), ("owed",), ""),
    "two_dates": ("two dates and no number of days", "Lender G Gold Loans", table(
        ("Date of notice", "28 December 2026"), ("Pledged item", "Gold ring"), ("Gold value", "Rs 42,000"), ("Amount due on the loan", "Rs 39,500"),
        ("Amount to regularise", "Rs 3,800"), ("Pay on or before", "11 January 2027")),
        (42_000, 39_500, 3_800, None, None), ("deadline_days",), ""),
    "extra_zero": ("a zero too many in the gold's value", "Lender H Gold Finance", table(
        ("Jewel", "Gold bangle"), ("Present value", "Rs 6,50,000"), ("Loan outstanding", "Rs 61,000"), ("Limit", "85%"),
        ("Amount to be paid", "Rs 5,750"), ("Pay within", "14 working days")),
        (650_000, 61_000, 5_750, 14, 85), ("gold_value",), ""),
    "two_periods": ("one time to pay and another to the auction", "Lender I Jewel Finance",
        table(("Gold pledged", "Pair of gold earrings"), ("Market value", "Rs 36,000"), ("Outstanding", "Rs 34,000"), ("Pay now", "Rs 3,400")) +
        "<p>Pay within 7 working days. If we do not hear from you, the jewel may be auctioned after 21 working days.",
        (36_000, 34_000, 3_400, 7, None), ("deadline_days",), ""),
    "hindi": ("in Hindi", "ऋणदाता J गोल्ड लोन", table(
        ("गिरवी रखा गहना", "सोने की चेन"), ("सोने का आज का मूल्य", "₹95,000"), ("कुल बकाया", "₹88,000"), ("सीमा", "85%"),
        ("अभी जमा करें", "₹7,250"), ("समय", "10 कार्य दिवस")),
        (95_000, 88_000, 7_250, 10, 85), (), ""),
    "photo": ("a tilted, dim, slightly blurred photo", "Lender K Gold Loans", table(
        ("Jewel pledged", "Gold necklace"), ("Present value of gold", "Rs 1,75,000"), ("Amount owed today", "Rs 1,62,000"), ("Loan-to-value limit", "85%"),
        ("Amount to be paid now", "Rs 13,250"), ("Pay within", "9 working days")),
        (175_000, 162_000, 13_250, 9, 85), (), "body{background:#6b6250}main{transform:rotate(3.2deg) scale(.9);background:#cfc6ae;filter:blur(.7px) contrast(.8)}"),
    "two_jewels": ("two jewels, each with a value, and a total", "Lender L Finance", table(
        ("Gold chain", "Rs 48,000"), ("Gold ring", "Rs 22,000"), ("Total value of gold", "Rs 70,000"), ("Total loan balance", "Rs 66,000"),
        ("Limit", "85%"), ("To be paid", "Rs 6,500"), ("Time to pay", "15 working days")),
        (70_000, 66_000, 6_500, 15, 85), (), ""),
    "words": ("amounts written with /- and again in words", "Lender M Gold Finance",
        ("<p>Re: your loan against one gold bangle.<p>Value of security: Rs. 1,12,500/- (Rupees One Lakh Twelve Thousand Five Hundred only)."
        "<p>Total dues: Rs. 1,04,000/- (Rupees One Lakh Four Thousand only).<p>Remit Rs. 8,375/- within 14 working days. LTV ceiling 85%."),
        (112_500, 104_000, 8_375, 14, 85), (), ""),
    "calendar_days": ("days, not working days, and a 75% limit", "Lender N Jewel Loans", table(
        ("Ornament", "Gold necklace"), ("Assessed value", "Rs 7,40,000"), ("Amount outstanding", "Rs 5,90,000"), ("Loan-to-value limit", "75%"),
        ("Amount payable now", "Rs 35,000"), ("Pay within", "20 days")),
        (740_000, 590_000, 35_000, 20, 75), ("deadline_days",), ""),
    "breakdown": ("principal, interest and charges before the total", "Lender O Gold Loans", table(
        ("Pledge", "Gold chain"), ("Gold value", "Rs 1,30,000"), ("Principal", "Rs 1,10,000"), ("Interest", "Rs 8,900"), ("Charges", "Rs 600"),
        ("Total owed", "Rs 1,19,500"), ("Limit", "85%"), ("Pay now", "Rs 9,000"), ("Within", "8 working days")),
        (130_000, 119_500, 9_000, 8, 85), (), ""),
}


def draw():
    from playwright.sync_api import sync_playwright
    FOLDER.mkdir(exist_ok=True)
    with sync_playwright() as p:
        page = p.chromium.launch().new_page(viewport={"width": 900, "height": 1100})
        for name, (_, lender, body, _, _, css) in NOTICES.items():
            page.set_content(f"""<!doctype html><style>body{{margin:0;font:26px Arial,"Nirmala UI",sans-serif;background:#fff}}main{{height:1100px;box-sizing:border-box;padding:70px}}
                h1{{font-size:42px;border-bottom:2px solid;padding-bottom:24px}}td{{padding:14px 60px 14px 0}}p{{line-height:1.6}}footer{{margin-top:70px;font-size:20px}}{css}</style>
                <main><h1>{lender}</h1>{body}<footer>SAMPLE. Made-up lender, person and amounts.</footer></main>""")
            page.screenshot(path=FOLDER / f"{name}.png")


def score(client=None):
    """[(name, {field: "right", "empty" or "wrong"}, whether the right boxes ask for a review, what was read)]"""
    client, rows = client or Sarvam(ROOT / "recordings"), []
    for name, (_, _, _, want, review, _) in NOTICES.items():
        got = from_notice(client, (FOLDER / f"{name}.png").read_bytes(), "image/png")
        marks = {f: "right" if got[f] == w else "empty" if got[f] is None else "wrong" for f, w in zip(FIELDS, want)}
        rows.append((name, marks, set(got["check"]) == set(review), got))
    return rows


def report(rows):
    lines = ["| Notice | What is hard about it | Right | Left empty | Wrong | Asks for the right review |", "| --- | --- | --- | --- | --- | --- |"]
    total = Counter()
    for name, marks, review, _ in rows:
        n = Counter(marks.values())
        total += n
        lines.append(f"| {name} | {NOTICES[name][0]} | {n['right']} | {n['empty']} | {n['wrong']} | {'yes' if review else 'no'} |")
    return [*lines, "", f"In all: {total['right']} of {sum(total.values())} figures right, {total['empty']} left empty, {total['wrong']} wrong."]


if __name__ == "__main__":
    if sys.argv[1:] == ["draw"]:
        draw()
    else:
        try:
            done = score()
        except NotRecorded:
            sys.exit("These readings are not bought yet. They cost 12 credits: see the top of this file.")
        print("\n".join(report(done)))
        for name, marks, _, got in done:
            if set(marks.values()) != {"right"}:
                print(name, marks, got)
