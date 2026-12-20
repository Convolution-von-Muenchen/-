"""Offline replication of taxi results and consistency checks on public aggregates."""

import json
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
from scipy.stats import poisson

from . import demo, diagnostics, followup, radius, replay
from .prepare import BASE, DAYS, INPUT, LATER, OUTPUT


def table(key):
    return pd.read_csv(OUTPUT / (key + ".csv"))


def same(frame, key):
    pd.testing.assert_frame_equal(
        frame, table(key), atol=2e-11, rtol=0, check_dtype=False, check_exact=False
    )


def taxi():
    for file, dates in [("taxi", DAYS), ("taxi_2026", LATER)]:
        with np.load(INPUT / (file + ".npz")) as source:
            np.testing.assert_array_equal(source["days"], dates.strftime("%Y%m%d").to_numpy(int))
            od = source["od"]
            load = source["load"]
            assert od.shape == (len(dates), 64, 65) and load.shape == (len(dates), 4, 64)
            np.testing.assert_array_equal(od.sum(axis=-1), load[:, 0])
            assert od.min() >= 0 and load.min() >= 0
            assert (load[:, 1] >= load[:, 2] + load[:, 3]).all()
            assert (load[:, 1] >= 60 * load[:, 0]).all() and (load[:, 1] <= 7200 * load[:, 0]).all()
    with TemporaryDirectory() as temporary, ExitStack() as stack:
        folder = Path(temporary)
        for module in [replay, followup, radius]:
            stack.enter_context(patch.object(module, "OUTPUT", folder))
        replay.main()
        followup.run()
        radius.main()
        files = list(folder.glob("*.csv"))
        assert len(files) == 9
        for path in files:
            same(pd.read_csv(path), path.stem)
    same(diagnostics.exchange(), "exchange")
    same(diagnostics.peaks(), "peaks")
    content = (BASE / "exchange.html").read_text(encoding="utf8")
    embedded = json.loads(content.split("const data=", 1)[1].split(";\n", 1)[0])
    fresh = demo.payload()
    for key in ["zones", "names", "groups"]:
        assert embedded[key] == fresh[key]
    np.testing.assert_allclose(embedded["stats"], fresh["stats"], rtol=0, atol=2e-12)
    assert set(p[0] for p in embedded["paths"]) == set(range(64))


def bikes():
    early = table("bike_replay").assign(sample="core")
    later = table("bike_2026")
    assert len(early) == 365 * 3 and len(later) == len(LATER) * 6
    operations = table("bike_operations")
    joined = pd.concat([early, later], ignore_index=True).merge(
        operations, on=["date", "sample", "policy", "rides"], validate="one_to_one"
    )
    assert len(joined) == len(operations) == len(early) + len(later)
    assert (joined.fleet >= joined.pooled).all() and (joined.myopic15 >= joined.b15).all()
    assert (joined.fleet <= joined.rides).all() and (joined.pooled >= 0).all()
    for frame, fields in [
        (joined, "rides cross b0 b5 b15 b30 unlimited"),
        (later, "cross hour b0 six unlimited"),
    ]:
        assert (frame[fields.split()] >= 0).all().all()
        assert (np.diff(frame[fields.split()].to_numpy(), axis=1) <= 0).all()
    for (_, sample), frame in joined.groupby([joined.date.str[:4], "sample"]):
        year = int(frame.date.iloc[0][:4])
        calendar = DAYS[366:] if year == 2025 else LATER
        if year == 2025:
            covered = table("bike_coverage").iloc[12:].set_index("month").internal
        else:
            covered = table("bike_coverage_2026").set_index("month")[sample]
        assert set(frame.policy) == {"cross", "day", "slot"}
        assert frame.groupby("date").pooled.nunique().eq(1).all()
        for policy, observations in frame.groupby("policy"):
            assert sorted(observations.date) == list(calendar.strftime("%Y-%m-%d"))
            monthly = observations.groupby(observations.date.str[:7]).rides.sum()
            assert list(monthly.index) == list(covered.index)
            np.testing.assert_array_equal(monthly, covered)
            if year == 2025:
                choice = table("bike_choices").query("year==2025 and policy==@policy").iloc[0]
                np.testing.assert_array_equal(
                    observations[["cross", "unlimited", "b0"]].sum(),
                    choice[["cross", "day", "slot"]].to_numpy(int),
                )
    same(diagnostics.comparison(), "bike_contrast")


def contacts():
    scores = table("contacts")
    bounds = table("heat")
    assert len(scores) == 54 and len(bounds) == 21 and bounds.certified.all()
    assert ((scores.AP >= 0) & (scores.AP <= 1) & (scores.P100 >= 0) & (scores.P100 <= 1)).all()
    np.testing.assert_allclose(scores.hits / scores.candidates, scores.prevalence, atol=1e-14)
    np.testing.assert_allclose(
        poisson.sf(bounds.degree, bounds.tau), bounds["tail"], atol=1e-14, rtol=0
    )
    assert (bounds.max_error <= bounds["tail"] + 1e-12).all()
    assert (bounds.gap > bounds["tail"] + 1e-12).all()
    third = bounds[bounds.day == 3]
    chosen = third.loc[third.AP.idxmax(), "tau"]
    np.testing.assert_array_equal(bounds.selected, bounds.tau == chosen)
    for day, rows in scores.groupby("day"):
        for _, part in rows.groupby("scope"):
            assert len(part) == 6 and part.hits.nunique() == part.candidates.nunique() == 1
        for key in ["hits", "candidates"]:
            total = rows.groupby("scope")[key].first()
            assert total["all"] == total["within"] + total["between"]
        expected = bounds[(bounds.day == day) & bounds.selected][["AP", "P100"]]
        observed = rows[(rows.scope == "all") & (rows.method == "heat")][["AP", "P100"]]
        np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-12)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Checks require assertions enabled")
    taxi()
    bikes()
    contacts()
    print("EXTENSIONS_OK")
