"""Commands: setup, demo, scenarios, test, export, reset, serve and bench. All run offline."""

from __future__ import annotations

import argparse
import json
import subprocess  # noqa: S404
import sys

from meridian import __version__, paths
from meridian.core.db import NotSynthetic, reset
from meridian.core.money import fmt


def _store() -> None:
    from meridian.stages import ledgerline, shared
    db = shared.open_store()
    try:
        ledgerline.load(db)
    finally:
        db.close()


def cmd_setup(_: argparse.Namespace) -> int:
    if sys.version_info < (3, 11):  # noqa: UP036
        print("Python 3.11 or newer is needed.")
        return 1
    _store()
    print(f"Ready. Dispute agent {__version__}, database at {paths.db_path()}")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Every run starts from a new store. The simulated provider's file goes with it, and nothing else is deleted."""
    from meridian.stages import s24_pipeline
    try:
        reset(paths.db_path())
        _store()
        if args.fresh:
            print(f"{s24_pipeline.fresh()} disputes are waiting and nobody has started them. "
                  "Run `python -m meridian serve`.")
            return 0
        out = s24_pipeline.demo()
    except NotSynthetic as exc:
        print(f"Refused: {exc}")
        return 1
    r = out["results"]
    w, q, bc = r["metrics"]["t-fins"], r["metrics"]["proposal_quality"], r["business_case"]
    print("Dispute agent (fictional company, synthetic data, no AI model called)")
    print(f"  {w['started']} disputes started: {w['states'].get('settled', 0)} refunded, "
          f"{w['states'].get('declined', 0)} declined, {w['escalation']['numerator']} handed to a person by policy")
    print(f"  {r['metrics']['replays']['sent']} repeated requests, {w['duplicate_effects']} second refunds")
    print(f"  {q['wrong']} of {q['proposals']} proposals were wrong and were stopped by a person")
    print(f"  Drafting: {fmt(bc['options']['agent_drafts']['monthly_gain_minor'], 0)} a month. Sending adds "
          f"{fmt(bc['sending_step']['monthly_gain_minor'], 0)}. (projected)")
    for name in ("acceptance", "recovery_drills"):
        print(f"  {name.replace('_', ' ').capitalize()}: {r[name]['checks_passed']} of {r[name]['checks']} checks")
    print(f"  Exports: {sum(f['count'] for f in out['manifest']['files'])} records in {paths.exports()}")
    return 0


def cmd_scenarios(_: argparse.Namespace) -> int:
    from meridian.stages import s24_scenarios, shared
    out = s24_scenarios.run_all()
    shared.write_json(paths.reports() / "scenarios_observed.json", out)
    for r in out["results"]:
        print(f"  {r['scenario']} {r['name']}: "
              f"{'passed' if r['passed'] else 'FAILED ' + json.dumps(r['differences'])}")
    print(f"{out['passed']} of {out['total']} passed")
    return 0 if out["passed"] == out["total"] else 1


def cmd_test(args: argparse.Namespace) -> int:
    return subprocess.call([sys.executable, "-m", "pytest", *args.rest])  # noqa: S603


def cmd_export(_: argparse.Namespace) -> int:
    from meridian.stages import shared
    from meridian.web import snapshot
    folder = paths.exports()
    problems = shared.verify(folder) if (folder / "manifest.json").exists() else ["run `demo` first"]
    problems = problems or snapshot.write()
    for p in problems:
        print(f"  PROBLEM {p}")
    print("Export blocked." if problems else f"Snapshot written to {paths.snapshot()}. Hygiene scan clean.")
    return 1 if problems else 0


def cmd_reset(_: argparse.Namespace) -> int:
    try:
        gone = [reset(p) for p in (paths.db_path(), paths.provider_path())]
        print("Synthetic database removed." if any(gone) else "Nothing to reset.")
    except NotSynthetic as exc:
        print(f"Refused: {exc}")
        return 1
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from meridian.web import server
    return server.run(args.port)


def cmd_bench(_: argparse.Namespace) -> int:
    from meridian.stages import s24_bench
    return s24_bench.main()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="python -m meridian", description=__doc__)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fn, text in (
            ("setup", cmd_setup, "check Python and create the local database"),
            ("scenarios", cmd_scenarios, "run scenario fixtures 10 to 12"),
            ("export", cmd_export, "write the read-only public snapshot after a hygiene scan"),
            ("reset", cmd_reset, "delete the synthetic database (refuses any other file)")):
        sub.add_parser(name, help=text).set_defaults(fn=fn)
    d = sub.add_parser("demo", help="play the scripted run and write reports and exports")
    d.add_argument("--fresh", action="store_true", help="start again and stop before the agent does, for a live demo")
    d.set_defaults(fn=cmd_demo)
    b = sub.add_parser("bench", help="measure speed on this machine")
    b.add_argument("--stage", type=int, choices=(24,), default=24, help=argparse.SUPPRESS)  # as bench.json records it
    b.set_defaults(fn=cmd_bench)
    t = sub.add_parser("test", help="run pytest; extra arguments are passed on")
    t.add_argument("rest", nargs=argparse.REMAINDER)
    t.set_defaults(fn=cmd_test)
    s = sub.add_parser("serve", help="start the local app on localhost")
    s.add_argument("--port", type=int, default=8023)
    s.set_defaults(fn=cmd_serve)
    args, more = p.parse_known_args(argv)
    if args.cmd == "test":  # options such as -k belong to pytest
        args.rest = [*args.rest, *more]
    elif more:
        p.error(f"unrecognized arguments: {' '.join(more)}")
    return args.fn(args)
