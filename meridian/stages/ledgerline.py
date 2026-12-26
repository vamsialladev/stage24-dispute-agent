"""Load the records that Ledgerline handed over: its two payment files, and the cases it left open.

Ledgerline is the fictional payment-matching product before this one. Its code is not here, only its files, unchanged:
`fixtures/stage-23/` (bank and processor rows) and `exports/stage-23/` (cases, with their events). They are
published with that product at https://github.com/vamsialladev/stage23-ledgerline.
"""

from __future__ import annotations

import csv
import json
from datetime import date

from meridian import paths
from meridian.core.clock import START, iso
from meridian.core.db import Database
from meridian.core.ids import canonical
from meridian.core.money import parse_amount
from meridian.stages.shared import customers

TENANT = "t-fins"
FEEDS = {"A": ("feed_a_bank.csv", "BNK-", "amount"), "B": ("feed_b_processor.csv", "STL-", "gross")}


def _record(feed: str, row: dict[str, str]) -> tuple:
    """One clean row, or a ValueError. Nothing is guessed, because a refund may depend on it."""
    _, prefix, amount = FEEDS[feed]
    if None in row or None in row.values():
        raise ValueError(f"wrong number of columns in feed {feed}")
    if not row["record_id"].startswith(prefix) or row["currency"] != "USD" or row["customer_id"] not in customers():
        raise ValueError(f"unexpected row in feed {feed}: {row['record_id']}")
    if parse_amount(row[amount]) == 0:
        raise ValueError(f"amount is zero: {row['record_id']}")
    return (row["record_id"], TENANT, feed, row["customer_id"], canonical(row), parse_amount(row[amount]),
            parse_amount(row["fee"]) if feed == "B" else 0, "USD", date.fromisoformat(row["booked_on"]).isoformat(),
            row["reference"].strip(), row["payee"].strip(), iso(START))


def _records(feed: str) -> list[tuple]:
    """The clean rows. The bank file holds three broken rows on purpose, and Ledgerline skipped them too."""
    seen: dict[str, tuple] = {}
    with (paths.FEEDS / FEEDS[feed][0]).open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                rec = _record(feed, row)
            except ValueError:
                continue
            seen.setdefault(rec[0], rec)
    return list(seen.values())


def load(db: Database) -> dict[str, int]:
    """All of it or none of it. A second call changes nothing."""
    if db.count("feed_records"):
        return {k: db.count(k) for k in ("feed_records", "cases", "case_events")}
    cases = json.loads((paths.LEDGERLINE / "disputed_exceptions.json").read_text(encoding="utf-8"))["records"]
    with db.tx() as c:
        for feed in FEEDS:
            c.executemany(f"INSERT INTO feed_records VALUES ({','.join('?' * 12)})", _records(feed))
        for x in cases:
            payment = next(r["record_id"] for r in x["source_records"] if r["feed"] == "A")
            c.execute("INSERT INTO cases VALUES (?,?,?,?,?,?,?)", (
                x["case_id"], x["tenant"], x["customer_id"], payment, x["value_minor"], x["currency"],
                x["events"][0]["ts"]))
            # The export keeps a hash of each event's payload and not the payload itself.
            c.executemany(f"INSERT INTO case_events VALUES ({','.join('?' * 11)})", [
                (e["event_id"], x["case_id"], x["tenant"], e["action_key"], e["actor"], e["ts"], e["state"],
                 e["prior_event_id"], e["type"], "{}", e["payload_hash"]) for e in x["events"]])
    return {k: db.count(k) for k in ("feed_records", "cases", "case_events")}
