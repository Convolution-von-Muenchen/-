"""Fetch missing files atomically and verify the published input snapshot."""

import hashlib
import shutil
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen


def verify_digest(path: Path, expected: str) -> None:
    with path.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    if actual != expected:
        raise ValueError(
            f"Source revision mismatch for {path.name}. Expected {expected}, found {actual}"
        )


def ensure_source(folder: Path, record: dict[str, str]) -> Path:
    filename = record["file"]
    if not filename or Path(filename).name != filename or not record["url"].startswith("https://"):
        raise ValueError("Invalid source manifest entry")
    path = folder / filename
    if path.exists():
        verify_digest(path, record["sha256"])
        return path
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Downloading {filename}", flush=True)
    with NamedTemporaryFile(dir=folder, suffix=".part", delete=False) as temp:
        partial = Path(temp.name)
    try:
        with (
            urlopen(record["url"], timeout=120) as response,
            partial.open("wb") as output,
        ):
            shutil.copyfileobj(response, output)
        verify_digest(partial, record["sha256"])
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)
    return path
