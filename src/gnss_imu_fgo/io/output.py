"""Fail before computation when a result path could replace immutable inputs."""

from pathlib import Path


def check_new_file(path, *, inputs=(), protected=()):
    """Validate a new output file; caller must still create it with mode 'x'."""
    original = Path(path)
    target = original.resolve()
    repo = Path(__file__).resolve().parents[3]
    roots = (*protected, Path("sources"), repo / "sources", repo.parent / "sources", repo / "data")
    if target in {Path(p).resolve() for p in inputs} or any(
        target.is_relative_to(Path(p).resolve()) for p in roots
    ):
        raise ValueError("Output overlaps immutable inputs, component, prior artifacts or sources")
    if original.is_symlink() or target.exists():
        raise FileExistsError("Choose a new output file to preserve existing data and evidence")
    return target


def write_new_text(path, text):
    """Exclusive creation also protects an artifact appearing after preflight."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x") as stream:
        stream.write(text)
