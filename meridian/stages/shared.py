"""Small helpers that several modules use: errors, redaction, people, money rounding, files and the store."""

from __future__ import annotations

import hashlib
import json
import re
import statistics
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from typing import Any

from meridian import paths
from meridian.core import scenario
from meridian.core.approvals import Identity, UnknownIdentity
from meridian.core.clock import START, iso
from meridian.core.db import Database


class InvalidRequest(ValueError):
    """The server answers 400."""


class InvalidState(RuntimeError):
    """The server answers 409."""


class NotFound(KeyError):
    """The server answers 404."""


_NUMBER_WORDS = r"account|acct|card|routing|iban|phone|tel|cuenta|tarjeta|tel[eé]fono|m[oó]vil|celular"


REDACTIONS = ((re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[email removed]"),
              (re.compile(r"(?i)\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b"),
               "[account number removed]"),
              (re.compile(r"(?<![\w-])\+?\(?\d(?:[\s()./-]{0,3}\d){8,18}(?!\d)"), "[number removed]"),
              # Shorter numbers go when a word beside them says what they are, or when they look like a phone number.
              (re.compile(rf"(?i)(\b(?:{_NUMBER_WORDS})\D{{0,20}}?)(?!\d{{4}}-\d\d-\d\d)\d[\d\s()./-]{{2,}}\d"),
               r"\1[number removed]"),
              (re.compile(r"(?<![\w$.,-])(?:\d{8,}|\d{3}[-. ]\d{4})(?![\w-])"), "[number removed]"))


def redact(note: str) -> str:
    """Personal details a customer types into the note are removed before anything is stored or logged."""
    for pattern, replacement in REDACTIONS:
        note = pattern.sub(replacement, note)
    return note


@lru_cache(maxsize=1)
def benchmarks() -> dict[str, dict[str, Any]]:
    data = json.loads((paths.CONFIG / "benchmarks.json").read_text(encoding="utf-8"))
    return {b["id"]: b for b in data["benchmarks"]}


@lru_cache(maxsize=1)
def identities() -> dict[str, Identity]:
    data = json.loads((paths.CONFIG / "identities.json").read_text(encoding="utf-8"))
    return {i["user_id"]: Identity(**i) for i in data["identities"]}


def identify(user_id: str | None) -> Identity:
    who = identities().get(user_id or "")
    if who is None:
        raise UnknownIdentity("unknown or missing identity")
    return who


@lru_cache(maxsize=1)
def customers() -> dict[str, dict[str, Any]]:
    data = json.loads((paths.CONFIG / "customers.json").read_text(encoding="utf-8"))
    return {c["customer_id"]: c for c in data["customers"]}


def cents(x: Fraction | int | float) -> int:
    """Half away from zero, once, at the end."""
    x = Fraction(x)
    whole = int((abs(x) * 2 + 1) // 2)
    return -whole if x < 0 else whole


def write_json(path: Path, body: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(body, indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8",
                    newline="\n")


def baseline() -> dict[str, Any]:
    return scenario.load_baseline(paths.CONFIG / "baseline.json")


def open_store(path: Path | None = None) -> Database:
    db = Database(path or paths.db_path())
    scenario.store(db, baseline(), iso(START))
    return db


def verify(folder: Path | None = None) -> list[str]:
    """Recompute every checksum in the manifest. Returns the problems found."""
    folder = folder or paths.exports()
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    bad = []
    for f in manifest["files"]:
        p = folder / f["name"]
        if not p.exists():
            bad.append(f"{f['name']} is missing")
        elif hashlib.sha256(p.read_bytes()).hexdigest() != f["sha256"]:
            bad.append(f"{f['name']} does not match its checksum")
    return bad


def fixture(sid: str) -> dict[str, Any]:
    return json.loads((paths.SCENARIO_FIXTURES / f"{sid}.json").read_text(encoding="utf-8"))


def _ms(samples: list[float]) -> dict[str, float]:
    q = statistics.quantiles(samples, n=100)
    return {"p50_ms": round(q[49] * 1000, 2), "p95_ms": round(q[94] * 1000, 2), "n": len(samples)}
