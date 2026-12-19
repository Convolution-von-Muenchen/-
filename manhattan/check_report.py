"""Regression checks for the printed report. Run after evaluate.py and diagnose.py."""

import numpy as np
import pandas as pd

from .verify import OUT, dates, loads, read


def results(name):
    return pd.read_csv(OUT / (name + ".csv"))


def rounded(actual, printed):
    np.testing.assert_allclose(100 * np.asarray(actual), printed, rtol=0, atol=0.0050001)


def main():
    sample = results("sample")
    assert sample.valid.sum() == 50085053 and sample.raw.sum() == 50556651
    compare = results("comparison").set_index(["period", "plan"])
    replay = compare.loc["replay"]
    assert replay.loc["old_peak", "pm_count_days"] == 0
    assert replay.loc["old_peak", "pm_time_days"] == 34
    groups = results("districts")
    quantities = loads[dates == 20200211, 4:6][0] @ np.eye(4)[groups.old_peak.to_numpy() - 1]
    assert quantities[0, 2] == 10341
    rounded(quantities[:, 2] / quantities.sum(axis=1), [29.27, 32.35])
    modes = ["count", "time", "budget"]
    for period, values in [
        ("train", [1, 0.53, 0.99]),
        ("validation", [0.85, 0.91, 0.93]),
        ("replay", [0.75, 1.42, 1.37]),
    ]:
        rounded(compare.loc[period].loc[modes, "E_time"], values)
    rounded(replay.loc[modes, "cut"], [56.94, 57.18, 55.95])
    assert replay.loc[modes, "am_time_days"].tolist() == [14, 59, 43]
    rounded(replay.loc[modes[:2], "E_overlap"], [0.75, 1.45])
    rounded(compare.loc["stress"].loc[modes + ["dual"], "E_time"], [2.63, 4.57, 1.81, 4.33])
    drift = results("drift").query("plan=='time' and group==1 and period=='replay'")
    rounded(
        drift[["train_share", "share", "origins", "duration"]].to_numpy()[0],
        [29.31, 32.68, 2.31, 1.07],
    )
    budget = results("budget").set_index("level").loc[[0.001, 0.0025, 0.005, 0.01, 0.02, 0.06]]
    rounded(budget.train_E_time, [0.09, 0.24, 0.47, 0.99, 1.73, 5.77])
    rounded(budget.train_cut, [64.60, 60.92, 58.54, 57.02, 56.32, 54.11])
    rounded(budget.replay_E_time, [0.23, 0.75, 0.87, 1.37, 1.89, 6.14])
    rounded(budget.replay_cut, [64.09, 59.73, 57.44, 55.95, 55.36, 52.86])
    dual = ["single", "two", "dual", "free"]
    rounded(replay.loc[dual, "cut"], [57.18, 57.22, 57.30, 57.45])
    rounded(replay.loc[dual, "E_time"], [1.42, 1.19, 1.11, 1.08])
    assert replay.loc[dual, "pm_time_days"].tolist() == [35, 16, 18, 20]
    assert np.array_equal(groups.time, groups.single)
    rounded(results("switching").iloc[[16]].replay_volume, [6.68])
    np.testing.assert_allclose(
        compare.loc["validation"].loc[dual, "J_split"],
        [0.69420, 0.69054, 0.69048, 0.68941],
        atol=0.000005,
    )
    exact = results("exact")
    assert exact.covers.sum() == 3 * 1919
    gaps = exact.filter(like="_gap")
    rounded(gaps.mean(), [8.54, 5.74, 2.84, 0.92])
    rounded(gaps.max(), [47.64, 38.71, 35.73, 14.29])
    assert (gaps < 1e-10).sum().tolist() == [4, 13, 19, 29]
    rounded(
        results("rolling").E_time,
        [
            0.73,
            0.73,
            0.90,
            0.90,
            0.97,
            0.83,
            0.92,
            0.72,
            0.67,
            0.72,
            1.43,
            0.88,
            0.85,
            1.83,
            1.40,
            0.96,
        ],
    )
    assert len(results("frontier")) == 44
    archive = read("archive")[:, 9:].astype(int)
    rank = (archive[:, :, None] == np.arange(1, 5)).argmax(axis=1).argsort(axis=1).argsort(axis=1)
    assert (
        len(archive) == 22466
        and len(np.unique(np.take_along_axis(rank, archive - 1, axis=1), axis=0)) == 22283
    )
    print("REPORT_OK")


if __name__ == "__main__":
    main()
