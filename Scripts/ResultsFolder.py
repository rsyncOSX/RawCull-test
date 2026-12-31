"""The one place where test results are saved: ~/RawCullTestResults, or RAWCULL_TEST_RESULTS.

It is outside the repository because results can hold private photos, and because the
performance benchmark must not write into the source tree it fingerprints.
"""
import datetime as dt
import os
from pathlib import Path


def results_root():
    return Path(os.environ.get('RAWCULL_TEST_RESULTS') or Path.home() / 'RawCullTestResults').expanduser().resolve()


def new_folder(name, root=None):
    """A new, empty folder such as 2026-12-31_143005-minimal, readable only by you."""
    root = Path(root).expanduser().resolve() if root else results_root()
    root.mkdir(parents=True, exist_ok=True)
    base = f'{dt.datetime.now():%Y-%m-%d_%H%M%S}-{name}'
    for number in range(1, 100):
        folder = root / (base if number == 1 else f'{base}-{number}')
        try:
            folder.mkdir(mode=0o700)
            return folder
        except FileExistsError:
            continue
    raise FileExistsError(f'Too many result folders named {base}')
