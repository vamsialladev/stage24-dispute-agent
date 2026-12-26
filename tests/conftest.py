from __future__ import annotations

import shutil

import pytest

from meridian import paths
from meridian.core import scenario
from meridian.stages import ledgerline, shared


@pytest.fixture(scope="session")
def base():
    return scenario.load_baseline(paths.CONFIG / "baseline.json")


@pytest.fixture
def assumptions(base):
    return dict(base["assumptions"])


@pytest.fixture(scope="session")
def demo_run(tmp_path_factory):
    """Ledgerline's records imported and nothing else: (counts, output folder, database path)."""
    root = tmp_path_factory.mktemp("demo")
    db = shared.open_store(root / "demo.db")
    counts = ledgerline.load(db)
    db.close()
    return counts, root, root / "demo.db"


@pytest.fixture(scope="session")
def demo24_run(demo_run, tmp_path_factory):
    """One full demo in a temporary folder, on a copy of the imported store: (summary, output folder, database path)."""
    from meridian.stages import s24_pipeline
    root = tmp_path_factory.mktemp("demo24")
    shutil.copytree(demo_run[1], root, dirs_exist_ok=True)
    mp = pytest.MonkeyPatch()
    mp.setenv("MERIDIAN_OUT", str(root))
    try:
        out = s24_pipeline.demo(root / "demo.db")
    finally:
        mp.undo()
    return out, root, root / "demo.db"


@pytest.fixture
def db(tmp_path):
    d = shared.open_store(tmp_path / "t.db")
    yield d
    d.close()
