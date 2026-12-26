"""Speed of the dispute agent's API on this machine, and whether the one-refund rule holds under load."""

from __future__ import annotations

import http.client
import json
import os
import platform
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from meridian import paths
from meridian.stages import s24_inputs, s24_pipeline, shared
from meridian.stages.s24_config import DISPUTE_AGENT
from meridian.stages.s24_drills import clean
from meridian.stages.shared import _ms

Job = tuple[str, str, dict[str, Any] | None]


def run(folder: Path, workers: int = 20, total: int = 300) -> dict[str, Any]:
    from meridian.web import server
    path, p = folder / "api.db", s24_pipeline.people()
    if s24_inputs.load()["fixture"]:
        raise RuntimeError("Stage 23's export is missing or changed, so the load is too small. Run the demo first.")
    s24_pipeline.fresh(path, daily_limit_minor=100_000_000)  # the load is the test here, not the limit
    desk = s24_pipeline.open_desk(path)
    desk.registry.delegate(p["a1"], DISPUTE_AGENT, 168)
    cases = s24_pipeline.refundable(desk, 99)
    jobs: dict[str, Job] = {}
    for c in cases:
        desk.start(p["a1"], c)
        s24_pipeline.approve(desk, c, p["r1"])
        q = desk.view(p["a1"], c)["request"]
        jobs[c] = ("POST", f"/cases/{c}/execute", {
            "action_key": q["action_key"], "account_ref": q["payload"]["account_ref"],
            "amount_minor": q["payload"]["amount_minor"]})
    s24_pipeline.close(desk)
    srv = server.make_server(path)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def one(job: Job) -> tuple[float, int]:
        method, url, body = job
        t = time.perf_counter()
        try:
            con = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=30)
            con.request(method, "/api/v1/stage24" + url, json.dumps(body) if body else None,
                        {"X-Meridian-User": "u-analyst-1", "Content-Type": "application/json"})
            r = con.getresponse()
            r.read()
            con.close()
            return time.perf_counter() - t, r.status
        except OSError:
            return time.perf_counter() - t, 599  # a refused connection is an error too, not a missing sample

    loads: dict[str, list[Job]] = {
        "read_case": [("GET", f"/cases/{cases[i % len(cases)]}", None) for i in range(total)],
        "refund_or_replay": [jobs[cases[i % len(cases)]] for i in range(total)]}
    out: dict[str, Any] = {"concurrent_clients": workers, "approved_refunds": len(cases)}
    for name, work in loads.items():
        t = time.perf_counter()
        with ThreadPoolExecutor(workers) as pool:
            got = list(pool.map(one, work))
        out[name] = _ms([g[0] for g in got]) | {
            "errors": sum(g[1] >= 400 for g in got), "requests_per_second": round(total / (time.perf_counter() - t)),
            "answers": {str(s): sum(g[1] == s for g in got) for s in sorted({g[1] for g in got})}}
    d = srv.RequestHandlerClass.app.desk
    out["after"] = {"provider_receipts": len(d.provider.receipts("t-fins")), "provider_calls": d.provider.refund_calls,
                    "duplicate_effects": len(d.stop_conditions("t-fins")["duplicate_effects"]),
                    "ledger_equals_receipts": clean(d)}
    srv.shutdown()
    srv.server_close()
    s24_pipeline.close(d)
    return out


def main() -> int:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        body = {"label": "synthetic · measured", "api": run(Path(tmp)),
                "machine": {"system": platform.system(), "python": platform.python_version(), "cpus": os.cpu_count()},
                "limits": "One laptop, one process, SQLite, a simulated provider on the same disk. It says nothing "
                          "about a hosted service or a real provider. The daily refund limit was raised, because "
                          "the 18 refunds together pass it.",
                "command": "python -m meridian bench --stage 24"}
    shared.write_json(paths.reports(24) / "bench.json", body)
    print(json.dumps(body, indent=2))
    a = body["api"]
    return 0 if a["after"]["provider_receipts"] == a["approved_refunds"] and not a["after"]["duplicate_effects"] else 1
