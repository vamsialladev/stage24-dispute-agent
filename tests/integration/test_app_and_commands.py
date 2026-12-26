"""The importer, the server's own defences, redaction, and the commands that write or delete files."""

from __future__ import annotations

import http.client
import json
import socket
import sqlite3
import threading
import time

import pytest
from helpers import copy_db

from meridian import cli, paths
from meridian.stages import ledgerline, shared
from meridian.web import server, snapshot

API = "/api/v1/stage24"
WHO = {"X-Meridian-User": "u-analyst-1", "Content-Type": "application/json"}


@pytest.fixture
def port(demo24_run, tmp_path, monkeypatch):
    monkeypatch.setenv("MERIDIAN_OUT", str(demo24_run[1]))
    s = server.make_server(copy_db(demo24_run[2], tmp_path / "web.db"))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s.server_address[1]
    s.shutdown()
    s.server_close()
    s.RequestHandlerClass.app.desk.provider.close()
    s.RequestHandlerClass.app.db.close()


def ask(port, method, path, body=None, headers=None):
    con = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
    con.request(method, path, body, headers or {})
    r = con.getresponse()
    text = r.read().decode("utf-8")
    con.close()
    return r.status, text, r.headers


# Ledgerline's records --------------------

def test_ledgerlines_records_are_imported_once_and_completely(db):
    first = ledgerline.load(db)
    cases = json.loads((paths.LEDGERLINE / "disputed_exceptions.json").read_text(encoding="utf-8"))["records"]
    assert first["cases"] == len(cases) and first["case_events"] == sum(len(c["events"]) for c in cases)
    lines = sum(len((paths.FEEDS / f[0]).read_text(encoding="utf-8").splitlines()) - 1
                for f in ledgerline.FEEDS.values())
    assert first["feed_records"] == 424 + 430 == lines - 3  # three broken rows were planted in the bank file
    assert ledgerline.load(db) == first


@pytest.mark.parametrize("change", [{"record_id": "XXX-1"}, {"currency": "EUR"}, {"customer_id": "CUS-999999"},
                                    {"amount": "ten"}, {"booked_on": "4 January"}])
def test_a_bad_payment_row_is_an_error_and_never_a_guess(change):
    good = {"record_id": "BNK-000001", "customer_id": "CUS-000001", "booked_on": "2027-01-04", "amount": "10.00",
            "currency": "USD", "reference": "", "payee": "Northgate Supplies"}
    assert ledgerline._record("A", good)[5] == 1000
    with pytest.raises(ValueError):
        ledgerline._record("A", {**good, **change})


# The server --------------------

def test_the_front_door_leads_to_the_decision(port):
    s, _, h = ask(port, "GET", "/")
    assert s == 303 and h["Location"] == "/agents" and ask(port, "GET", "/agents")[0] == 200


def test_unknown_identity_is_401(port):
    assert ask(port, "GET", f"{API}/cases")[0] == 401
    assert ask(port, "GET", f"{API}/cases", headers={"X-Meridian-User": "u-nobody"})[0] == 401


def test_other_sites_cannot_reach_the_app(port):
    assert ask(port, "GET", f"{API}/cases", headers={**WHO, "Host": "evil.test"})[0] == 403
    assert ask(port, "POST", f"{API}/recover", "{}", {**WHO, "Origin": "http://evil.test"})[0] == 403
    form = {**WHO, "Content-Type": "application/x-www-form-urlencoded"}
    assert ask(port, "POST", f"{API}/recover", "x=1", form)[0] == 400
    assert ask(port, "POST", f"{API}/recover", "x" * 40_000, WHO)[0] == 400


def test_a_refused_large_request_still_gets_its_answer(port):
    """Closing with unread data made Windows drop the answer, when the body was still on its way."""
    for host, status in ((f"127.0.0.1:{port}", b" 400 "), ("evil.test", b" 403 ")):
        with socket.create_connection(("127.0.0.1", port), timeout=20) as s:
            s.sendall(f"POST {API}/recover HTTP/1.1\r\nHost: {host}\r\nX-Meridian-User: u-operator-1\r\n"
                      "Content-Type: application/json\r\nContent-Length: 200000\r\n\r\n".encode())
            for _ in range(4):  # the answer is already waiting while the body still arrives
                time.sleep(0.1)
                s.sendall(b"x" * 50_000)
            time.sleep(0.1)
            assert status in s.recv(4096).split(b"\r\n")[0]


@pytest.mark.parametrize("raw", ["not json", "[1]", '{"a": ' * 5000, '{"action": 1}'])
def test_malformed_bodies_are_400_not_500(port, raw):
    assert ask(port, "POST", f"{API}/simulate", raw, {**WHO, "X-Meridian-User": "u-operator-1"})[0] == 400


def test_pages_have_security_headers_and_hide_errors(port, monkeypatch):
    s, text, head = ask(port, "GET", "/agents")
    assert s == 200 and "script-src 'self'" in head["Content-Security-Policy"] and "Python" not in head["Server"]
    assert "<script>" not in text and " style=" not in text and "onclick" not in text
    monkeypatch.setattr("meridian.web.stage24.report", lambda *_: 1 / 0)
    s, text, _ = ask(port, "GET", "/agents")
    assert s == 500 and "by zero" not in text and "Traceback" not in text


# Redaction --------------------

@pytest.mark.parametrize("note", [
    "Write to jo@example.com", "IBAN GB29 NWBK 6016 1331 9268 19", "Card 4111 1111 1111 1111",
    "Call +1 (555) 010-9999", "account 12345"])
def test_personal_details_are_removed_from_a_reason(note):
    assert "removed]" in shared.redact(note) and not any(ch.isdigit() for ch in shared.redact(note))


def test_ordinary_amounts_dates_and_invoices_stay():
    note = "Invoice INV-260013-001 for $1,250.00 on 2027-01-12"
    assert shared.redact(note) == note


# Commands --------------------

@pytest.mark.parametrize("bad", [
    "see private-notes.md", "key sk-abcdefghijklmnop1234", "AKIA" + "ABCDEFGHIJKLMNOP", "$5 · unverified",
    "I led a team of 20", "C:\\Users\\someone\\file", "write to a.person@company.com"])
def test_hygiene_scan_blocks_and_writes_nothing(monkeypatch, tmp_path, bad):
    monkeypatch.setenv("MERIDIAN_OUT", str(tmp_path))
    monkeypatch.setattr(snapshot, "build_24", lambda _=None: {"index.html": f"synthetic data {bad}"})
    assert snapshot.write() and not (tmp_path / "dist").exists()


def test_csv_cannot_start_a_formula():
    assert "'=1+1" in snapshot._csv([{"a": "=1+1"}], ["a"])


def test_hygiene_report_matches_the_snapshot(demo24_run, monkeypatch):
    monkeypatch.setenv("MERIDIAN_OUT", str(demo24_run[1]))
    saved = json.loads((paths.ROOT / "reports" / "stage-24" / "hygiene_scan.json").read_text(encoding="utf-8"))
    assert saved["files_scanned"] == len(snapshot.build_24(demo24_run[2])) and saved["problems"] == []


def test_committed_reports_match_the_code(demo24_run):
    """The saved figures are what this code produces. The revision is the only difference, and it is set in CI."""
    for kind in ("reports", "exports"):
        for p in (demo24_run[1] / kind / "stage-24").iterdir():
            if p.name not in ("manifest.json", "evidence.json"):  # these two name the revision
                assert p.read_bytes() == (paths.ROOT / kind / "stage-24" / p.name).read_bytes(), p.name


def test_reset_command_removes_only_synthetic_files(tmp_path, monkeypatch, capsys):
    mine = tmp_path / "real.db"
    c = sqlite3.connect(mine)
    c.execute("CREATE TABLE customers (x)")
    c.commit()
    c.close()
    monkeypatch.setenv("MERIDIAN_DB", str(mine))
    for command in ("reset", "demo"):
        assert cli.main([command]) == 1 and mine.exists() and "Refused" in capsys.readouterr().out
    monkeypatch.setenv("MERIDIAN_DB", str(tmp_path / "ours.db"))
    assert cli.main(["setup"]) == 0 and cli.main(["reset"]) == 0
    assert not (tmp_path / "ours.db").exists()


def test_a_fresh_demo_can_be_started_twice(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MERIDIAN_DB", str(tmp_path / "day.db"))
    for _ in range(2):
        assert cli.main(["demo", "--fresh"]) == 0 and "53 disputes are waiting" in capsys.readouterr().out
