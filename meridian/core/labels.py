"""Origin and status are two separate labels. A measured result on synthetic data shows both."""

from __future__ import annotations

ORIGINS = ("synthetic", "public", "authorized enterprise")
STATUSES = ("measured", "projected", "target", "unverified")


class LabelError(ValueError):
    pass


def check(origin: str, status: str) -> None:
    if origin not in ORIGINS:
        raise LabelError(f"unknown origin {origin!r}")
    if status not in STATUSES:
        raise LabelError(f"unknown status {status!r}")


def label(origin: str, status: str) -> str:
    check(origin, status)
    return f"{origin} · {status}"


def publishable(origin: str, status: str) -> bool:
    check(origin, status)
    return status != "unverified"
