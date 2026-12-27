"""Dispute Agent Results Explorer: the saved results of Stage 24, read-only.

It reads committed files in `reports/stage-24/`, `reports/real-runs/` and `exports/stage-24/`. It calls no AI model,
needs no key, runs no test and saves nothing. Run it:

    python -m pip install -r explorer/requirements.txt
    python -m streamlit run explorer/streamlit_app.py

Fictional company, synthetic data.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import streamlit as st  # noqa: E402

from explorer import figures as fx  # noqa: E402
from explorer.real import pointer, real_tab  # noqa: E402

REPO = "https://github.com/vamsialladev/stage24-dispute-agent"
CASE_STUDY = "https://vamsialla.com/projects/dispute-agent.html"
COLOURS = {"PASS": "green", "FAIL": "red", "HOLD": "orange"}
STATES = {
    "settled": "Refunded",
    "declined": "Declined",
    "manual_exception": "Manual exception",
    "awaiting_approval": "Awaiting approval",
    "with_a_person": "With a person",
}
OPTIONS = {
    "manual": "Manual, as today",
    "agent_drafts": "Agent drafts, a person approves and sends",
    "agent_sends": "Agent drafts and sends, a person approves",
    "full_autonomy": "Agent alone, nobody approves",
}
ASSUMPTIONS = {
    "monthly_disputes": "Disputes a month",
    "reviewer_miss_bp": "Wrong proposals a reviewer misses",
    "review_minutes_with_agent": "Minutes to review one proposal",
    "manual_minutes_per_dispute": "Minutes per dispute by hand",
    "minutes_saved_on_handed_over_case": "Minutes saved on a case the agent hands over",
    "minutes_to_send_a_refund": "Minutes to send a refund by hand",
    "recovered_after_wrong_payment_bp": "Money recovered after a wrong refund",
    "manual_wrong_payment_bp": "Refunds that go wrong by hand",
    "agent_wrong_payment_bp": "Refunds that go wrong when the agent sends",
    "fixed_monthly_execute_minor": "Monthly cost of sending",
}


def md(text: str) -> str:
    """Streamlit reads a pair of dollar signs as a formula, so every one is escaped."""
    return text.replace("$", r"\$")


def words(code: str | None) -> str:
    return (code or "").replace("_", " ")


def when(ts: str) -> str:
    return ts.replace("T", " ").rstrip("Z")


def tried(key: str, amount: float) -> str:
    return fx.render(amount, "bp" if key.endswith("_bp") else "usd" if key.endswith("_minor") else "plain")


def table(rows: list[dict[str, Any]]) -> None:
    st.dataframe(rows, hide_index=True, width="stretch")


def source(f: fx.Figure, key: str) -> None:
    with st.popover("Source", key=f"src-{key}-{f.id}"):
        st.markdown(md(f"**{f.label}:** {fx.value(f)}  \n{fx.basis(f)}"))
        st.code("\n".join(f"{x} = {fx.stored(f.file, x)}" for x in f.fields), language=None, wrap_lines=True)
        st.caption("Money is stored in cents, and rates in hundredths of a percent.")
        st.markdown(f"[{f.file}]({REPO}/blob/main/{f.file})")


def rows(figures: list[fx.Figure], group: str) -> None:
    for f in (x for x in figures if x.group == group):
        name, value, result, button = st.columns([5, 2.4, 1.2, 1.4], vertical_alignment="center")
        name.markdown(md(f.label + (f"  \n:gray[{f.note}]" if f.note else "")))
        value.markdown(md(f"**{fx.value(f)}**"))
        result.markdown(f":{COLOURS[f.result]}-badge[{f.result}]" if f.result else "")
        with button:
            source(f, group)


def decision_tab(figures: list[fx.Figure]) -> None:
    d, *others = fx.records("decisions")
    st.warning(md(f"**{d['recommendation']}** {d['rationale']}"))
    pointer()
    st.markdown(f"**The question:** {d['question']}")
    main = [f for f in figures if f.group == "decision"]
    for column, f in zip(st.columns(len(main)), main, strict=True):
        with column:
            st.metric(f.label, fx.value(f).replace("$", r"\$"), help=md(f.note))
            source(f, "top")
    st.subheader("Before the agent may send refunds")
    st.markdown(md("\n".join(f"{i}. {c}." for i, c in enumerate(d["conditions_for_sending"], 1))))
    st.subheader("What was considered")
    st.table(
        [
            {
                "Option": md(a["name"]),
                "Decision": "Recommended" if a["chosen"] else "Not recommended",
                "Why": md(a["reason"]),
            }
            for a in d["alternatives"]
        ]
    )
    left, right = st.columns(2)
    left.markdown(md(f"**Who disagreed**  \n{d['dissent']}"))
    right.markdown(md(f"**When we look again**  \n{d['reopen_trigger']}"))
    st.markdown(md(f"**Where it stands**  \n{d['approval_status']}"))
    for other in others:
        with st.expander(md(f"{other['question']} {other['recommendation']}")):
            st.markdown(md(other["rationale"]))
            st.markdown(md(f"**Who disagreed:** {other['dissent']}"))
    st.caption(
        "The people who disagree and decide here are simulated. Dates in the data follow the project's simulated "
        "calendar, in 2027."
    )


def once_tab(figures: list[fx.Figure]) -> None:
    st.markdown(
        "Every case has one key for life. A repeated request, a crash or an outage must never lead to a second refund."
    )
    rows(figures, "once")
    st.subheader("What was tried")
    st.table(
        [
            {"Test": d["what"], "Checks passed": f"{sum(c['passed'] for c in d['checks'])} of {len(d['checks'])}"}
            for name in ("acceptance", "recovery_drills")
            for d in fx.data(f"reports/stage-24/{name}.json")["drills"]
        ]
    )
    t = fx.data("reports/stage-24/recovery_timeline.json")
    st.subheader("After the 24-hour outage")
    st.markdown(
        f"The worker had crashed after the provider paid. Recovery asked for receipts first. "
        f"**{len(t['recovered_from_receipt'])}** refund was recorded from its receipt and not paid again, "
        f"**{len(t['sent_again'])}** were sent, and **{len(t['manual_exceptions'])}** went to a person because an "
        "approval or a delegation had run out."
    )
    table(
        [
            {
                "When (simulated)": when(e["ts"]),
                "Phase": words(e["phase"]),
                "What happened": words(e["what"]),
                "Case": e["case_id"] or "",
                "Why": ", ".join(words(c) for c in e["codes"]),
            }
            for e in t["entries"]
            if e["phase"] != "unresolved"
        ]
    )
    st.caption("The payment provider is simulated and no money moves. Synthetic · measured.")


def proposals_tab(figures: list[fx.Figure]) -> None:
    st.markdown(
        "Paying once does not make a refund right. Some payments had already settled in two parts. The agent cannot "
        "see that, so it proposed to refund them."
    )
    rows(figures, "proposals")
    st.subheader("How the 53 disputes ended")
    m = fx.data("reports/stage-24/workflow_metrics.json")["t-fins"]
    st.table([{"Result": STATES[k], "Disputes": str(n)} for k, n in m["states"].items()])
    st.subheader("What the agent may do")
    st.table(
        [
            {"Action": words(a["action"]), "Allowed": a["allowed"], "Needs": a["needs"]}
            for a in fx.data("reports/stage-24/permissions.json")["agents"]
            if a["agent_id"] == "AGT-240001"
        ]
    )
    st.caption("One scripted run on synthetic cases. The script chose the paths. Synthetic · measured.")


def business_tab(figures: list[fx.Figure]) -> None:
    rows(figures, "business")
    b = fx.data("reports/stage-24/business_case.json")
    st.subheader("What each option is worth a month, against today")
    st.table(
        [
            {
                "Option": OPTIONS[k],
                "Time and cash": md(fx.money(o["monthly_gain_minor"])),
                "Of which cash": md(fx.money(o["cash_change_minor"])),
                "One-time cost": md(fx.money(o["one_time_minor"])),
                "Payback": fx.render(o["payback_months"], "months") if k != "manual" else "",
            }
            for k, o in b["options"].items()
        ]
    )
    st.subheader("What would change the answer")
    st.table(
        [
            {
                "Assumption": f"{ASSUMPTIONS[x['assumption']]} (plan: {md(tried(x['assumption'], x['planned']))})",
                "Tried": md(tried(x["assumption"], x[end]["value"])),
                "Drafting": md(fx.money(x[end]["drafting_gain_minor"])),
                "Sending adds": md(fx.money(x[end]["sending_gain_minor"])),
            }
            for x in b["sensitivity"]
            for end in ("low", "high")
        ]
    )
    st.caption(
        "One assumption changes at a time. Amounts are a month. The volumes, minutes and running costs are fictional "
        "planning figures. Synthetic · projected."
    )


def cases_tab() -> None:
    asked = fx.records("action_requests")
    latest = {r["case_id"]: r for r in asked if r["latest"]}
    receipts = {r["case_id"]: r for r in fx.records("receipts")}
    st.markdown(
        f"The {len(latest)} refunds the agent proposed. The other 26 of the 53 disputes went to a person, because "
        "policy allows no refund for them yet."
    )
    known = sorted({r["case_state"] for r in latest.values()})
    states = st.multiselect("Result", known, format_func=STATES.get, key="states")
    shown = [r for r in latest.values() if not states or r["case_state"] in states]
    st.caption(f"Showing {len(shown)} of {len(latest)} proposals.")
    table(
        [
            {
                "Case": r["case_id"],
                "Amount": fx.money(r["payload"]["amount_minor"], cents=True),
                "Result": STATES[r["case_state"]],
                "Decided by": ", ".join(a["approver"] for a in r["approvals"]),
                "Receipt": receipts[r["case_id"]]["receipt_id"] if r["case_id"] in receipts else "",
            }
            for r in shown
        ]
    )
    pick = st.selectbox("Open one proposal", [r["case_id"] for r in shown], key="case")
    st.markdown("**What was asked, and who answered**")
    table(
        [
            {
                "Version": r["request_version"],
                "Amount": fx.money(r["payload"]["amount_minor"], cents=True),
                "Asked (simulated time)": when(r["requested_at"]),
                "For": r["on_behalf_of"],
                "Answer": a.get("outcome", "none yet"),
                "By": a.get("approver", ""),
                "Reason": a.get("reason", ""),
            }
            for r in asked
            if r["case_id"] == pick
            for a in (r["approvals"] or [{}])
        ]
    )
    if pick in receipts:
        r = receipts[pick]
        how = {"execution": "when it was sent", "receipt_after_crash": "from the provider's receipt, after the crash"}
        st.info(
            md(
                f"**Paid once:** {fx.money(r['amount_minor'], cents=True)}, receipt {r['receipt_id']}, "
                f"{when(r['executed_at'])}. Recorded {how.get(r['ledger_source'], words(r['ledger_source']))}."
            )
        )


def evidence_tab(figures: list[fx.Figure]) -> None:
    left, right = st.columns([3, 2])
    text = left.text_input("Search the figures", key="search")
    groups = right.multiselect("Part", list(fx.GROUPS), format_func=fx.GROUPS.get, key="groups")
    shown = fx.search(figures, text, groups)
    st.caption(f"Showing {len(shown)} of {len(figures)} figures.")
    table(
        [
            {
                "Figure": f.label,
                "Value": fx.value(f),
                "Basis": fx.basis(f),
                "File": f.file,
                "Field": ", ".join(f.fields),
            }
            for f in shown
        ]
    )
    st.subheader("The evidence register")
    table(
        [
            {
                "ID": e["evidence_id"],
                "Method": e["method"],
                "Status": e["status"],
                "Limits": e["limitations"],
                "File": e["artifact"],
            }
            for e in fx.records("evidence")
        ]
    )
    m = fx.data(f"{fx.EXPORTS}/manifest.json")
    st.caption(f"Made by revision `{m['code_revision'][:7]}` of the private working repository, with "
               f"`{m['producer_command']}`, seed {m['seed']}.")


def main() -> None:
    st.set_page_config(page_title="Dispute Agent Results Explorer", page_icon="🧾", layout="wide")
    st.title("Dispute Agent Results Explorer")
    st.markdown(
        "May an agent send dispute refunds after a person approves each one? These are the **saved results**. "
        "Nothing runs here, and every headline figure has a **Source** button."
    )
    st.info(
        "**Fictional company, synthetic data. This page calls no AI model.** The agent's steps are ordinary code, "
        "the payment provider is simulated and no money moves. The agent app itself runs on one computer and is not "
        "hosted."
    )
    figures = fx.load()
    tabs = st.tabs([*fx.GROUPS.values(), "Proposals", "Evidence"])

    def real(shown: list[fx.Figure]) -> None:
        real_tab(shown, rows)

    for tab, show in zip(tabs, (decision_tab, real, once_tab, proposals_tab, business_tab), strict=False):
        with tab:
            show(figures)
    with tabs[5]:
        cases_tab()
    with tabs[6]:
        evidence_tab(figures)
    st.divider()
    st.caption(
        f"[Case study and demo video]({CASE_STUDY}) · [Code and reports]({REPO}) · Read-only: no model, no key, no "
        "sign-in. Built by Vamsi Alla."
    )


main()
