"""The public, read-only snapshot, and the hygiene scan it must pass before anything is written to its folder."""

from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path
from typing import Any

from meridian import paths
from meridian.core.approvals import Identity
from meridian.stages import s24_export, s24_pipeline, shared
from meridian.web.pages24 import AgentSite

STATIC = Path(__file__).parent / "static"
PATTERNS = {
    "a private file name": r"\bprivate-[a-z]+|\bHANDOFF\.md",
    "a credential": r"\bsk-[A-Za-z0-9_-]{16,}|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{20,}"
                    r"|-----BEGIN [A-Z ]*PRIVATE KEY|\bxox[abp]-[0-9A-Za-z-]{10,}",
    "an unverified figure": r"·\s*unverified|\"status\":\s*\"unverified\"",
    "an unsupported experience claim": r"\b(?:I|we) (?:managed|led|grew|saved|increased revenue)\b"
                                       r"|\bour (?:real )?customers (?:saw|saved)\b|\bin production at\b",
    "a personal path or address": r"[A-Z]:\\\\?Users\\|/home/\w+/|[\w.+-]+@(?!example\.)[\w-]+\.(?:com|org|net|io)\b",
}


def scan(files: dict[str, str]) -> list[str]:
    problems = []
    for name, text in files.items():
        for what, pattern in PATTERNS.items():
            hit = re.search(pattern, text, re.IGNORECASE if "claim" in what else 0)
            if hit:
                problems.append(f"{name} contains {what}: {hit.group(0)[:40]!r}")
        if name.endswith(".html"):
            if "synthetic data" not in text and "invent" not in text and "made-up" not in text:
                problems.append(f"{name} does not say its data is synthetic")
            if "<form" in text:
                problems.append(f"{name} contains a form; the snapshot is read-only")
    return problems


def _csv(rows: list[dict[str, Any]], fields: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fields, extrasaction="ignore", lineterminator="\n")
    w.writeheader()
    for r in rows:
        # A leading formula sign would run in a spreadsheet, so text cells never start with one.
        w.writerow({k: f"'{v}" if isinstance(v, str) and v[:1] in "=+-@" else v for k, v in r.items()})
    return buf.getvalue()


def build_24(db_path: Path | None = None) -> dict[str, str]:
    """The dispute agent's recorded example, with every case it started."""
    site = AgentSite(static=True)
    desk = s24_pipeline.open_desk(db_path)

    def load(folder: Path, name: str) -> Any:
        return json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    reports, exports = paths.reports(24), paths.exports(24)
    try:
        who = Identity("svc-snapshot", "Snapshot", "service", "t-fins")
        rows = desk.list(who)
        if not rows or not (exports / "manifest.json").exists():
            raise FileNotFoundError("run `python -m meridian demo` first")
        w, case = load(reports, "workflow_metrics"), load(reports, "business_case")
        rights = load(reports, "permissions")
        files = {"index.html": site.home(load(exports, "decisions")["records"], w, case),
                 "queue.html": site.queue(rows, w["t-fins"], False, True),
                 "registry.html": site.registry(desk.registry.agents(), rights["agents"], rights["people"],
                                                load(reports, "spending")["agents"]),
                 "recovery.html": site.recovery(*(load(reports, n) for n in (
                     "recovery_timeline", "recovery_drills", "acceptance", "scenarios_observed"))),
                 "business-case.html": site.business_case(case)}
        for r in rows:
            files[f"case-{r['case_id']}.html"] = site.case(desk.view(who, r["case_id"]))
    finally:
        s24_pipeline.close(desk)
    for name in ("app.css", "app.js"):
        files[name] = (STATIC / name).read_text(encoding="utf-8")
    for name in (*(f"{x}.json" for x in s24_export.RECORDS), "manifest.json"):
        files[f"data/{name}"] = (exports / name).read_text(encoding="utf-8")
    for name in ("business_case", "acceptance", "recovery_drills", "spending", "workflow_metrics"):
        files[f"data/{'report_' if name == 'workflow_metrics' else ''}{name}.json"] = (
            reports / f"{name}.json").read_text(encoding="utf-8")
    files["data/permission_matrix.csv"] = _csv(rights["agents"], list(rights["agents"][0]))
    files["data/cases.csv"] = _csv(rows, ["case_id", "customer_id", "value_minor", "currency", "reason", "state",
                                          "updated_at"])
    return files


def write(db_path: Path | None = None, stage: int = 24) -> list[str]:
    """Scan first, then write. If anything is found, no file is written."""
    try:
        files = build_24(db_path)
    except FileNotFoundError as exc:
        return [str(exc)]
    problems = scan(files)
    if problems:
        return problems
    out = paths.snapshot(stage)
    for old in (p for p in out.rglob("*") if p.is_file()):
        old.unlink()
    for name, text in files.items():
        p = out / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")
    shared.write_json(paths.reports(stage) / "hygiene_scan.json",
                            {"files_scanned": len(files), "patterns": sorted(PATTERNS), "problems": problems,
                             "command": "python -m meridian export"})
    return []
