"""How the real model run counts: a share and its 95% interval. From Stage 29. The app does not use it."""

from __future__ import annotations

from math import sqrt
from typing import Any

Z = 1.959963984540054  # 95%, both sides


def wilson(passed: int, cases: int) -> tuple[int, int] | None:
    """The 95% Wilson interval in hundredths of a percent. None without cases."""
    if cases == 0:
        return None
    p, z2 = passed / cases, Z * Z
    mid, half = p + z2 / (2 * cases), Z * sqrt(p * (1 - p) / cases + z2 / (4 * cases * cases))
    low, high = ((mid + s * half) / (1 + z2 / cases) for s in (-1, 1))
    return max(0, round(low * 10000)), min(10000, round(high * 10000))


def rate(passed: int, cases: int) -> dict[str, Any]:
    return {"passed": passed, "cases": cases, "interval_bp": wilson(passed, cases)}
