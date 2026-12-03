"""Writing an output so that a failed save leaves an existing file as it was."""

import tempfile
from collections.abc import Callable
from pathlib import Path


def write(out: Path, save: Callable[[Path], None]) -> None:
    """Save `out` with its function to a scratch file beside it, then replace it. A save that
    fails, or a destination that is a directory, leaves it as it was. The scratch directory sits
    beside the destination, on the same filesystem, so the replace is atomic."""
    if out.is_dir():
        raise IsADirectoryError(f"{out} is a directory")
    with tempfile.TemporaryDirectory(dir=out.parent, prefix=".pianoize-") as scratch:
        partial = Path(scratch) / out.name
        save(partial)
        partial.replace(out)
