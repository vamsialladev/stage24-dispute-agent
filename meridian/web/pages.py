"""The page around every page: header, notice, persona switch, errors. `static=True` leaves out every form."""

from __future__ import annotations

from html import escape
from typing import Any

from meridian.core.approvals import Identity
from meridian.core.money import fmt
from meridian.stages.shared import identities


def esc(x: Any) -> str:
    return escape(str(x), quote=True)


def words(x: str) -> str:
    return esc(x.replace("_", " "))


def _signed(x: int) -> str:
    cls = "good" if x > 0 else "bad" if x < 0 else ""
    return f'<span class="{cls}">{"+" if x > 0 else ""}{fmt(x, 0)}</span>'


def _months(x: float | None) -> str:
    return "never" if x is None else f"{x:g} months"


class Site:
    brand = ""
    nav: tuple[tuple[str, str], ...] = ()
    root = "/"
    home_path = "/"  # where switching persona leads, if not to the decision page

    def __init__(self, static: bool = False):
        self.static = static

    def url(self, page: str) -> str:
        raise NotImplementedError

    def notice(self) -> str:
        raise NotImplementedError

    def asset(self, name: str) -> str:
        return name if self.static else f"/static/{name}"

    def page(self, title: str, body: str, *, current: str = "", who: Identity | None = None) -> str:
        links = "".join(
            f'<li><a href="{self.url(k)}"{" aria-current=page" if k == current else ""}>{esc(v)}</a></li>'
            for k, v in self.nav)
        nav = f'<nav aria-label="Main"><ul>{links}</ul></nav>'
        persona = "" if self.static else self._persona(who, self.home_path)
        return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex">
<title>{esc(title)} · {self.brand}</title>
<link rel="stylesheet" href="{self.asset('app.css')}">
<link rel="icon" href="data:,">
<script src="{self.asset('app.js')}" defer></script>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="notice"><div class="wrap"><p>{self.notice()}</p></div></div><div class="wrap"><div class="bar"><a class="brand" href="{self.url('home')}">{self.brand}</a>{nav}{persona}</div></div></header>
<main id="main"><div class="wrap">
{body}
</div></main>
</body>
</html>
"""

    @staticmethod
    def _persona(who: Identity | None, home: str) -> str:
        """Customers are left out: this app has no page for them."""
        back = f'<input type="hidden" name="next" value="{home}">'
        opts = "".join(f'<option value="{i.user_id}"{" selected" if who and i.user_id == who.user_id else ""}>'
                       f'{esc(i.name)} ({esc(i.role)})</option>' for i in identities().values() if i.role != "customer")
        return (f'<form class="inline" method="post" action="/session"><div><label for="persona">Viewing as</label>'
                f'<select id="persona" name="user_id">{opts}</select></div>{back}<button class="quiet">Switch</button></form>')

    def error(self, code: int, message: str, who: Identity | None = None) -> str:
        title = {403: "You cannot open this", 404: "We could not find that"}.get(code, "That did not work")
        return self.page(title, f'<h1>{title}</h1><p>{esc(message)}</p><p><a href="{self.root}">Go to the decision page</a>, '
                                'or switch who you are viewing as at the top.</p>', who=who)
