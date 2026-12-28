"""The page itself, in a browser, on saved answers. Run: uv run --group browser pytest -q tests/browser"""
import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

sync = pytest.importorskip("playwright.sync_api")
expect = sync.expect
ROOT = Path(__file__).parents[2]
CONDITION = "Manager must approve the bangle valuation"
LOANS = [(150_000, [("Necklace", 150_000, True)], 14), (60_000, [("Chain", 60_000, False)], 14),
         (20_000, [("Bangle 1", 30_000, False), ("Bangle 2", 30_000, False)], 60)]


def serve(port):
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "api.main:app", "--port", str(port), "--log-level", "warning"],
                              cwd=ROOT, env=os.environ | {"SARVAM_MODE": "replay"})
    for _ in range(100):
        try:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1)
            return server
        except OSError:
            time.sleep(0.1)
    server.kill()
    raise RuntimeError("the server did not start")


@pytest.fixture(scope="module")
def site():
    if not (ROOT / "web/dist/index.html").exists():
        pytest.skip("build the page first: npm run build --prefix web")
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = serve(port)
    yield f"http://127.0.0.1:{port}"
    server.kill()


@pytest.fixture(scope="module")
def chromium():
    with sync.sync_playwright() as p:
        browser = p.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def page(chromium, site):
    context = chromium.new_context(viewport={"width": 1440, "height": 900}, base_url=site, reduced_motion="reduce")
    context.grant_permissions(["clipboard-read", "clipboard-write"])
    page = context.new_page()
    page.set_default_timeout(8_000)
    page.goto("/")
    yield page
    context.close()


def press(page, name, **kw):
    page.get_by_role("button", name=name, **kw).first.click()


def enter(page, loans=LOANS, cash=25_000, submit=True):
    """Fill in the form for the visitor's own loans."""
    press(page, "Enter my loans")
    for i, (owed, jewels, days) in enumerate(loans):
        if i:
            press(page, "Add another loan")
        box = page.locator("fieldset.white").nth(i)
        for n, (name, value, keep) in enumerate(jewels):
            if n:
                box.get_by_role("button", name="Add more gold to this loan").click()
            box.get_by_label("Gold you pledged").nth(n).fill(name)
            box.get_by_label("Its value today").nth(n).fill(str(value))
            box.get_by_label("Don't risk this one").nth(n).set_checked(keep)
        box.get_by_label("What you still owe").fill(str(owed))
        box.get_by_label("Working days left to pay").fill(str(days or ""))
    page.get_by_label("Cash you can pay now").fill(str(cash))
    if submit:
        press(page, "See what I need to pay")


SAYS = {("necklace", "extra"): ("yes_if", CONDITION), ("bangle", "Free one"): "Yes", ("bangle", "fee to free"): 1_500, ("bangle", "days"): 2}


def reply(page, says):
    """Answer whatever is being asked, until the plan is on screen."""
    page.get_by_role("button", name=re.compile("See what to ask first|See my plan")).click()
    while True:
        title = page.locator("#call-title")
        expect(page.locator(".dock")).to_have_attribute("aria-busy", "false")
        words = title.inner_text()
        if words.startswith("Your plan"):
            return
        before = page.locator(".call").inner_text()
        if words == "Check this number":
            press(page, "Accept", exact=True)
        else:
            asked = page.locator(".answers").get_by_role("group").or_(page.locator(".answers label")).first
            about = asked.get_attribute("aria-label") or asked.inner_text()
            answer = next((a for (who, what), a in says.items() if who in words and what.lower() in about.lower()), None)
            if isinstance(answer, int):
                page.locator(".answers input").fill(str(answer))
                press(page, "Give this number")
            elif isinstance(answer, tuple):
                press(page, "Yes, with a condition")
                page.get_by_label("What is the condition?").fill(answer[1])
                press(page, "Save the condition")
            elif about.startswith(("Combine", "Take", "Free")):
                press(page, answer or "No", exact=True)
            else:
                press(page, "They don't know")
        page.wait_for_function("old => document.querySelector('.call')?.innerText !== old", arg=before)


def test_a_condition_stays_until_the_paper_settles_it(page):
    """The review's own case: a condition on the necklace lender's yes and a fee of 1,500."""
    enter(page)
    reply(page, SAYS)
    expect(page.locator(".figure")).to_have_text("₹10,500")
    for place in (".route", ".board", ".letters", ".still-open"):
        expect(page.locator(place)).to_contain_text(CONDITION)
    expect(page.locator(".next-steps")).to_contain_text("takes Bangle 2 and that its condition is met, review the move")
    press(page, "Copy letter")
    copied = page.evaluate("navigator.clipboard.readText()")
    assert copied.count(CONDITION) == 2  # in Tamil and in English
    confirm = page.get_by_role("button", name="Mark as confirmed in writing")
    confirm.click()
    page.get_by_label(re.compile("It names Bangle 2")).check()
    confirm.click()
    expect(page.locator(".route")).to_contain_text("Pending condition")  # still open: the browser holds the form back
    page.reload()
    expect(page.locator(".route")).to_contain_text(f"Pending condition. The necklace lender: “{CONDITION}”")
    page.get_by_label(re.compile("It names Bangle 2")).check()
    page.get_by_label(re.compile("this condition is met")).check()
    confirm.click()
    expect(page.locator(".route")).to_contain_text("Confirmed by you")


def test_a_no_can_be_looked_at_before_it_happens(page):
    """The preview opens beside the condition, changes nothing, and shows what recording the no really does."""
    enter(page)
    reply(page, SAYS)
    page.locator(".still-open li", has_text=CONDITION).get_by_role("button", name="What if they say no?").click()
    preview = page.locator(".preview")
    expect(preview.locator(".verdict li").first).to_have_text("You would need ₹12,000 more.")
    expect(preview.get_by_role("row", name="Cash needed")).to_contain_text("₹10,500₹22,500")
    expect(page.locator(".figure")).to_have_text("₹10,500")
    press(page, "Close the preview")
    expect(preview).to_have_count(0)
    press(page, "They said no")
    expect(page.locator(".figure")).to_have_text("₹22,500")
    expect(page.locator(".route")).to_contain_text("Refused, plan redone")


def test_coming_back_days_later(page):
    enter(page)
    reply(page, SAYS)
    press(page, "Close plan")
    kept = page.locator(".kept")
    expect(kept).to_contain_text("₹10,500 needed now")
    expect(kept).to_contain_text("3 letters are not confirmed yet")
    expect(kept).to_contain_text("1 condition is still open")
    page.evaluate("""() => { const k = "midas-plan-summary", s = JSON.parse(localStorage[k]);
        s.changed = "2026-01-05T10:00:00Z"; localStorage[k] = JSON.stringify(s); }""")
    press(page, "Continue my plan")
    expect(page.locator(".note")).to_contain_text("You last changed this plan on 5 January")
    expect(page.locator(".route")).to_contain_text(CONDITION)
    expect(page.locator(".steps [aria-current=step]")).to_have_text("Confirm")


def test_changing_a_loan_says_what_to_ask_again(page):
    enter(page)
    reply(page, SAYS)
    press(page, "My loans")
    page.get_by_label("Cash you can pay now").fill("30000")
    press(page, "See what I need to pay")
    expect(page.locator(".terms")).to_contain_text("You have ₹30,000")
    expect(page.locator(".route")).to_contain_text(CONDITION)  # cash changes no lender's answer
    press(page, "My loans")
    page.locator("fieldset.white").nth(2).get_by_label("What you still owe").fill("24000")
    press(page, "See what I need to pay")
    again = page.locator(".next-steps", has_text="Ask these again")
    expect(again).to_contain_text("The bangle lender")
    expect(again).to_contain_text("free one jewel")
    expect(page.locator(".next-steps", has_text="Ask these again")).not_to_contain_text("take an extra jewel")  # that yes was about the same bangle


def test_a_refresh_in_the_middle_of_a_question(page):
    enter(page)
    press(page, "See what to ask first")
    asked = page.locator("#call-title").inner_text()
    page.reload()
    expect(page.locator("#call-title")).to_have_text(asked)


def test_a_notice_fills_the_form_and_keeps_what_was_typed(page):
    enter(page, [(140_000, [("Chain", 60_000, False), ("Ring", 20_000, True)], None)], submit=False)
    press(page, "Try it with a sample notice")
    loan = page.locator("fieldset.white").first
    expect(loan.get_by_label("Gold you pledged").first).to_have_value("necklace")
    expect(loan.get_by_label("What you still owe")).to_have_value("150000")
    expect(loan).to_contain_text("The notice says “Amount owed today Rs 1,50,000”. You had typed ₹1,40,000.")
    expect(loan.get_by_label("Gold you pledged").nth(1)).to_have_value("Ring")  # the notice names one jewel, the loan has two
    owed = loan.locator("label", has_text="What you still owe")
    expect(owed).to_contain_text("Read from the notice")
    owed.locator("input").fill("145000")
    expect(owed).to_contain_text("Entered by you")
    press(page, "See what I need to pay")
    expect(page.locator(".pledges")).to_contain_text("₹1,45,000")


def test_a_notice_with_no_balance_asks_for_it(page):
    page.route("**/notice/sample", lambda route: route.fulfill(json={
        "lender": None, "jewel": None, "gold_value": None, "owed": None, "demand": 22_500, "deadline_days": None, "limit": None,
        "lines": {"demand": "Pay Rs 22,500"}, "check": {"owed": "The notice asks for a payment but does not say what you still owe."}}))
    enter(page, [("", [("Chain", 60_000, False)], None)], submit=False)
    press(page, "Try it with a sample notice")
    loan = page.locator("fieldset.white").first
    expect(loan.locator("label", has_text="What you still owe")).to_contain_text("Needs review")
    expect(loan).to_contain_text("does not say what you still owe")
    expect(loan.locator("label", has_text="Working days left")).to_contain_text("Assumed")
    expect(loan.get_by_label("Its value today")).to_have_value("60000")
    expect(loan.locator("label", has_text="Its value today")).to_contain_text("Entered by you")


def test_a_failed_reading_loses_nothing(page):
    page.route("**/notice/sample", lambda route: route.fulfill(status=503, json={"detail": "down"}))
    enter(page, LOANS[1:2], submit=False)
    press(page, "Try it with a sample notice")
    expect(page.get_by_role("alert")).to_contain_text("Your entered figures are still here.")
    expect(page.get_by_label("What you still owe")).to_have_value("60000")
    press(page, "See what I need to pay")
    expect(page.locator(".pledges")).to_contain_text("₹60,000")
