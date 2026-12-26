from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import expect

from meridian.stages.shared import identify

pytestmark = pytest.mark.browser
AXE = Path(os.environ.get("AXE_PATH", Path(__file__).parents[2] / "node_modules/axe-core/axe.min.js"))
A1, R1, OP, RISK, PM = "u-analyst-1", "u-reviewer-1", "u-operator-1", "u-risk-1", "u-product-1"


def a_case(site, state):
    return next(c["case_id"] for c in site[1].desk.list(identify(A1)) if c["state"] == state)


def every_page(site):
    waiting = f"/agents/case/{a_case(site, 'awaiting_approval')}"
    return [("/agents", PM), ("/agents/queue", OP), ("/agents/registry", A1), ("/agents/registry", RISK),
            ("/agents/recovery", OP), ("/agents/business-case", PM), (waiting, R1), (waiting, A1),
            (f"/agents/case/{a_case(site, 'settled')}", OP), (f"/agents/case/{a_case(site, 'declined')}", A1)]


def press(page, form, button="button[type=submit]"):
    """Send one form and return what the page then says."""
    page.locator(f"form[data-api$='{form}'] {button}").first.click()
    said = page.locator(f"form[data-api$='{form}'] [role=status]").first
    expect(said).not_to_be_empty()
    return said.inner_text()


def test_keyboard_only_approval(agent_site, open_page):
    """No mouse: open the case from the queue, confirm the check, give a reason, approve, read the answer."""
    case = a_case(agent_site, "awaiting_approval")
    page = open_page("/agents/queue", R1)

    def tab_to(selector):
        for _ in range(90):
            page.keyboard.press("Tab")
            if page.evaluate("s => document.activeElement.matches(s)", selector):
                assert page.evaluate("getComputedStyle(document.activeElement).outlineStyle") != "none"
                return
        raise AssertionError(f"Tab never reached {selector}")
    tab_to(f"a[href$='{case}']")
    page.keyboard.press("Enter")
    page.wait_for_url(f"**/agents/case/{case}")
    tab_to("input[name=checked]")
    page.keyboard.press("Space")
    tab_to("#why-yes")
    page.keyboard.type("No late or split settlement in the bank file")
    tab_to("form[data-api$=approve] button")
    page.keyboard.press("Enter")
    expect(page.locator("form[data-api$=approve] [role=status]")).to_have_text("Approved.")
    assert page.evaluate("document.activeElement.matches('[data-reload]')")
    page.keyboard.press("Enter")
    expect(page.locator(".lead")).not_to_contain_text("Awaiting approval")  # the updated page has arrived
    got = agent_site[1].desk.view(identify(R1), case)["approvals"]
    assert [(a["approver"], a["outcome"]) for a in got] == [(R1, "approved")]


def test_refund_replay_outage_and_recovery_in_the_browser(new_day, open_page):
    """The path the demo video follows."""
    desk = new_day[1].desk
    case, other = [c["case_id"] for c in desk.list(identify(A1))
                   if c["reason"] == "no_settlement_found" and c["value_minor"] < 100000][:2]
    page = open_page("/agents/registry", A1)
    page.fill("#hours-AGT-240001", "48")
    assert press(page, "AGT-240001/delegate") == "Delegated."
    page = open_page(f"/agents/case/{case}", A1)
    press(page, "start")
    page.locator("form[data-api$=start] [data-reload]").click()
    page = open_page(f"/agents/case/{case}", A1, expect_errors=True)
    assert "Await human approval" in press(page, "execute") and desk.provider.refund_calls == 0
    page = open_page(f"/agents/case/{case}", R1)
    page.check("input[name=checked]")
    page.fill("#why-yes", "Checked the bank file")
    press(page, "approve")
    page = open_page(f"/agents/case/{case}", A1)
    assert press(page, "execute") == "Refunded."
    page = open_page(f"/agents/case/{case}", A1)
    assert press(page, "execute").startswith("Nothing was sent") and desk.provider.refund_calls == 1

    for user, act in ((A1, "start"), (R1, "approve")):
        page = open_page(f"/agents/case/{other}", user)
        if act == "approve":
            page.check("input[name=checked]")
            page.fill("#why-yes", "Checked the bank file")
        press(page, act)
    page = open_page("/agents/queue", OP)
    page.get_by_role("button", name="Take the provider down").click()
    expect(page.get_by_text("Done.")).to_be_visible()
    page = open_page(f"/agents/case/{other}", A1, expect_errors=True)
    press(page, "execute")
    page = open_page("/agents/queue", OP)
    assert "Refunds are paused" in page.inner_text(".verdict")
    page.get_by_role("button", name="Bring the provider back").click()
    expect(page.get_by_text("Done.")).to_be_visible()
    page = open_page("/agents/queue", OP)
    assert press(page, "recover") == "Recovery finished."
    page = open_page(f"/agents/case/{other}", A1)
    assert "Refunded" in page.inner_text(".lead") and desk.provider.refund_calls == 2


def test_drafting_only_in_the_browser(new_day, open_page):
    """A risk officer's switch is off: the agent drafts, a reviewer approves, an analyst sends it by hand."""
    desk = new_day[1].desk
    case = next(c["case_id"] for c in desk.list(identify(A1))
                if c["reason"] == "no_settlement_found" and c["value_minor"] < 100000)
    page = open_page("/agents/registry", OP)
    page.fill("#mode-AGT-240001", "Drafting only, before the pilot")
    assert press(page, "AGT-240001/mode") == "It only drafts now."
    assert "Let it send" not in open_page("/agents/registry", OP).inner_text("main")
    assert "Let it send" in open_page("/agents/registry", RISK).inner_text("main")
    page = open_page("/agents/registry", A1)
    page.fill("#hours-AGT-240001", "48")
    press(page, "AGT-240001/delegate")
    press(open_page(f"/agents/case/{case}", A1), "start")
    page = open_page(f"/agents/case/{case}", A1)
    assert "once it is approved" in page.inner_text("main") and page.locator("form[data-api$=execute]").count() == 0
    page = open_page(f"/agents/case/{case}", R1)
    page.check("input[name=checked]")
    page.fill("#why-yes", "Checked the bank file")
    press(page, "approve")
    assert press(open_page(f"/agents/case/{case}", A1), "take") == "It is yours to send."
    page = open_page(f"/agents/case/{case}", A1, 375, expect_errors=True)
    assert page.evaluate("document.documentElement.scrollWidth") <= 375
    if AXE.exists():
        page.evaluate(AXE.read_text(encoding="utf-8"))
        assert page.evaluate("axe.run().then(r => r.violations.map(v => v.id + ': ' + v.nodes[0].html))") == []
    assert "no receipt" in press(page, "confirm")
    page = open_page(f"/agents/case/{case}", A1)
    assert press(page, "simulate") == "Sent on the provider's screen."
    assert press(page, "confirm") == "Refunded."
    text = open_page(f"/agents/case/{case}", OP).inner_text("main")
    assert "sent by hand" in text and "A person is sending it" in text
    assert len(desk.provider.receipts("t-fins")) == 1


def test_emergency_stop_in_the_browser(agent_site, open_page):
    page = open_page("/agents/registry", A1)
    page.fill("#stop-AGT-240001", "Something looks wrong")
    assert press(page, "AGT-240001/suspend") == "Suspended."
    page = open_page("/agents/registry", OP)
    assert "Something looks wrong" in page.inner_text("main") and page.locator("form[data-api$=reinstate]").count() == 0
    page = open_page("/agents/registry", RISK)
    page.fill("#free-AGT-240001", "Reviewed, no fault found")
    assert press(page, "AGT-240001/reinstate") == "Working again."


def test_paused_queue_filters_and_empty_state(agent_site, open_page):
    desk = agent_site[1].desk
    page = open_page("/agents/queue", OP)
    for group in ("awaiting_approval", "manual_exception", "with_a_person", "writes_paused", ""):
        page.select_option("#group", group)
        want = [c for c in desk.list(identify(OP)) if group in ("", c["state"])]
        assert int(page.inner_text("#shown")) == page.locator("#cases tbody tr:visible").count() == len(want)
        assert page.locator("#none").is_visible() == (not want)
    assert not [c for c in desk.list(identify(OP)) if c["state"] == "writes_paused"]  # so the empty state was seen


@pytest.mark.parametrize("width", [375, 1280])
def test_agent_pages_at_two_widths_without_errors(agent_site, open_page, width):
    for path, user in every_page(agent_site):
        page = open_page(path, user, width)
        assert page.evaluate("document.documentElement.scrollWidth") <= width, f"{path} scrolls sideways at {width}"
        assert page.locator("h1").count() == 1, path


def test_timeline_reads_at_375_px(agent_site, open_page):
    """On a phone each event is a block of labelled lines, with nothing cut off."""
    page = open_page(f"/agents/case/{a_case(agent_site, 'settled')}", OP, 375)
    rows = page.locator("table").last.locator("tbody tr")
    assert rows.count() >= 7
    for i in range(rows.count()):
        text = rows.nth(i).inner_text()
        assert "2027-01-0" in text and "refund-policy-" in text
    cut = "[...document.querySelectorAll('main .scroll')].filter(e => e.scrollWidth > e.clientWidth + 1).length"
    assert page.evaluate(cut) == 0


def test_agent_scenario_edit_and_reset(agent_site, open_page):
    page = open_page("/agents/business-case", PM)
    page.fill("#f-monthly_disputes", "600")
    page.click("form[data-api$=scenarios] button")
    page.wait_for_url("**/agents/business-case?scenario=*")
    assert "Saved plan" in page.inner_text("table") and "The saved plan has not changed" in page.inner_text("main")
    page.get_by_role("link", name="Back to the saved plan").click()
    page.wait_for_url("**/agents/business-case")
    assert page.input_value("#f-monthly_disputes") == "1200"


@pytest.mark.parametrize("dark", [False, True])
def test_agent_pages_pass_axe(agent_site, open_page, dark):
    if not AXE.exists():
        pytest.skip("axe-core is not installed; set AXE_PATH")
    for path, user in every_page(agent_site):
        page = open_page(path, user, dark=dark)
        page.evaluate(AXE.read_text(encoding="utf-8"))
        found = page.evaluate("axe.run().then(r => r.violations.map(v => v.id + ': ' + v.nodes[0].html))")
        assert found == [], f"{path}: {found}"
