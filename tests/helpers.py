from __future__ import annotations

import shutil

from meridian import paths


def copy_db(source, target):
    """The database and the simulated provider's own file, which belong together."""
    shutil.copy(source, target)
    if paths.provider_path(source).exists():
        shutil.copy(paths.provider_path(source), paths.provider_path(target))
    return target
