"""The Results Explorer page itself. Needs Streamlit, so it is skipped where only the app's own tools are installed."""

from __future__ import annotations

from pathlib import Path

import pytest

testing = pytest.importorskip("streamlit.testing.v1")
APP = str(Path(__file__).resolve().parents[2] / "explorer" / "streamlit_app.py")


@pytest.fixture
def page():
    at = testing.AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    return at


def text(at) -> str:
    return " ".join(
        str(x.value) for kind in ("markdown", "info", "warning", "caption", "title") for x in getattr(at, kind)
    )


def test_it_opens_on_the_decision_and_says_what_it_is(page):
    assert "Test the reviewers first." in page.warning[0].value
    assert "Fictional company, synthetic data. No AI model is called." in page.info[0].value
    assert [m.value.replace("\\", "") for m in page.metric] == ["0 in 27 repeats", "8 of 27", "$1,387", "$210"]
    assert [t.label for t in page.tabs] == [
        "Decision",
        "Paying once",
        "Wrong proposals",
        "Business",
        "Proposals",
        "Evidence",
    ]


def test_proposals_can_be_filtered_and_opened(page):
    page.multiselect(key="states").set_value(["declined"]).run()
    assert not page.exception and "Showing 8 of 27 proposals." in text(page)
    page.multiselect(key="states").set_value([]).run()
    page.selectbox(key="case").set_value("CASE-000190").run()
    assert not page.exception and "from the provider's receipt, after the crash" in text(page)


def test_the_figures_can_be_searched(page):
    page.text_input(key="search").set_value("8 of 27").run()
    assert not page.exception and "Showing 1 of 21 figures." in text(page)


def test_dollar_signs_never_turn_into_formulas(page):
    for x in (*page.markdown, *page.warning, *page.info):
        assert "$" not in x.value.replace("\\$", ""), x.value[:80]
