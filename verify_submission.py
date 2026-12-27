"""Check the published results locally without installing a plug-in or downloading trips."""

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BENCH = ROOT / "plugins" / "FastMatrixIO" / "benchmarks"


def run(*args):
    env = dict(os.environ)
    env.update(
        PYTHONDONTWRITEBYTECODE="1",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="1",
        MKL_NUM_THREADS="1",
        PYTHONUTF8="1",
    )
    print(">>> python", *args, flush=True)
    subprocess.run([sys.executable, *args], check=True, cwd=ROOT, env=env)


def check_files():
    entries = (ROOT / "docs" / "reproduction.sha256").read_text(encoding="utf-8").splitlines()
    for line in entries:
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise ValueError(f"File differs from the published snapshot: {name}")
    print(f"{len(entries)} files verified against the package manifest.", flush=True)


def main():
    if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
        raise RuntimeError("Run Python in normal mode with assertions enabled.")
    for pin in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        package, expected = pin.split("==")
        if version(package) != expected:
            raise RuntimeError(f"Install the pinned dependency {pin}.")
    check_files()
    run("-m", "unittest", "discover", "-s", "tests", "-v")
    run("-m", "manhattan", "verify")
    run("-m", "extensions.verify")
    run("-m", "manhattan.paper", "--check")
    with tempfile.TemporaryDirectory() as folder:
        timing = Path(folder) / "times.csv"
        shutil.copyfile(BENCH / "times.csv", timing)
        run("plugins/FastMatrixIO/tests/analyze.py", str(timing))
        generated = timing.with_name("summary.csv").read_text(encoding="utf-8")
        if generated != (BENCH / "summary.csv").read_text(encoding="utf-8"):
            raise ValueError("Plugin timing summary differs from the archived CSV.")
    print("SUBMISSION_OK")


if __name__ == "__main__":
    main()
