"""Reproduce or validate the repository from its root with python -m manhattan."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from .paths import OUT, RAW


def recompute(destination: Path) -> None:
    from . import diagnose, evaluate, verify

    verify.main(destination)
    evaluate.main(destination)
    diagnose.boundaries()
    diagnose.drift(destination)
    diagnose.rolling(destination)


def compare_results(destination: Path) -> None:
    import pandas as pd

    filenames = {file.name for file in destination.glob("*.csv")}
    published = {file.name for file in OUT.glob("*.csv")}
    if not filenames or filenames != published:
        raise ValueError(f"Unexpected table set: {sorted(filenames ^ published)}")
    for filename in sorted(filenames):
        pd.testing.assert_frame_equal(
            pd.read_csv(destination / filename),
            pd.read_csv(OUT / filename),
            check_exact=False,
            rtol=1e-9,
            atol=1e-11,
            obj=filename,
        )
    decisions = "decisions.json"
    actual = json.loads((destination / decisions).read_text(encoding="utf8"))
    expected = json.loads((OUT / decisions).read_text(encoding="utf8"))
    pd.testing.assert_series_equal(
        pd.Series(actual), pd.Series(expected), check_exact=False, rtol=1e-9, atol=1e-11
    )
    print(f"Matched {len(filenames)} tables and selection decisions.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reproduce the Manhattan study from the repository root."
    )
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser(
        "verify", help="Recalculate published tables in temporary storage and check the report."
    )
    actions.add_parser(
        "rebuild", help="Regenerate tables, report figures and demo from solver output."
    )
    actions.add_parser("demo", help="Rebuild the single-file offline demo.")
    prepare = actions.add_parser(
        "prepare",
        help="Download missing TLC data, validate checksums and regenerate solver inputs.",
    )
    prepare.add_argument(
        "--raw", type=Path, default=RAW, help="Directory for original Parquet files."
    )
    args = parser.parse_args()
    if not __debug__:
        parser.error("Verification requires Python assertions. Remove -O or PYTHONOPTIMIZE.")
    for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ.setdefault(variable, "1")
    if args.action == "prepare":
        from . import aggregate, instances

        aggregate.aggregate(args.raw)
        instances.main()
        return
    if args.action == "verify":
        from . import check_report

        with TemporaryDirectory(prefix="manhattan-verify-") as directory:
            recompute(Path(directory))
            compare_results(Path(directory))
        check_report.main()
        return
    if args.action == "rebuild":
        from . import figures

        recompute(OUT)
        figures.main()
    from . import demo

    demo.main()
    print("Wrote demo/index.html")


if __name__ == "__main__":
    main()
