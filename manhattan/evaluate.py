"""Fixed choices from training and validation, followed by temporal replay."""

import json

import numpy as np
import pandas as pd

from .verify import (
    OUT,
    adj,
    align,
    close,
    dates,
    flows,
    loads,
    names,
    periods,
    raw,
    read,
    valid,
    weekend,
)

WINDOWS = [
    "count",
    "time",
    "am_count",
    "am_time",
    "pm_count",
    "pm_time",
    "am_overlap",
    "pm_overlap",
]


def daily(plan, days):
    labels = np.atleast_2d(plan).astype(int)
    groups = labels[weekend[days].astype(int) % len(labels)]
    classes = labels.max()
    allocation = np.eye(classes)[groups - 1]
    values = loads[days] @ allocation
    share = values / values.sum(axis=-1, keepdims=True)
    worst = abs(share - 1 / classes).max(axis=2)
    excess = np.maximum(worst - 0.2 / classes, 0)
    gap = pd.DataFrame(excess, columns=WINDOWS)
    gap["E_count"] = excess[:, [0, 2, 4]].mean(axis=1)
    gap["E_time"] = excess[:, [1, 3, 5]].mean(axis=1)
    gap["E_overlap"] = excess[:, [1, 6, 7]].mean(axis=1)
    gap["max_time"] = worst[:, [1, 3, 5]].max(axis=1)
    gap["date"] = dates[days]
    gap["weekend"] = weekend[days]
    between = groups[:, :, None] != groups[:, None, :]
    gap["border"] = (between * adj).sum(axis=(1, 2)) / adj.sum()
    rides = flows[days, 0]
    gap["pairs"] = rides.sum(axis=(1, 2)) - np.trace(rides, axis1=1, axis2=2)
    gap["cut"] = (rides * between).sum(axis=(1, 2)) / gap.pairs
    assert np.isfinite(gap.to_numpy(float)).all()
    return gap


def summarize(data):
    grouped = data.groupby("weekend").cut
    type_max = (grouped.max() * grouped.size()).sum() / len(data)
    result = dict(
        days=len(data),
        cut=data.cut.mean(),
        worst_cut=data.cut.max(),
        border=data.border.mean(),
        E_count=data.E_count.mean(),
        E_time=data.E_time.mean(),
        E_overlap=data.E_overlap.mean(),
        worst_day=int(data.loc[data.E_time.idxmax(), "date"]),
        p95_time=data.E_time.quantile(0.95),
    )
    for name in WINDOWS:
        result[name + "_days"] = int((data[name] > 1e-12).sum())
        result[name + "_mean"] = data[name].mean()
    result["any_time_days"] = int((data.E_time > 1e-12).sum())
    result["J_split"] = (result["cut"] + type_max + result["border"]) / 2 + 3 * result["E_time"]
    result["J"] = (result["cut"] + result["worst_cut"] + result["border"]) / 2 + 3 * result[
        "E_time"
    ]
    return result


def frontier(archive):
    selected = []
    best = np.inf
    for index in np.lexsort((archive[:, 0].round(12), archive[:, 6].round(12))):
        if archive[index, 0] < best - 1e-12:
            selected.append(index)
            best = archive[index, 0]
    return selected


def choose(archive, destination=OUT):
    valid_days = periods["validation"]
    ranked = []
    for cap, number, cut in read("limits"):
        if number and cap <= 0.01:
            summary = summarize(daily(archive[int(number) - 1, 9:], valid_days))
            ranked.append((max(summary["E_time"] - 0.01, 0), summary["cut"], cap, int(number)))
    over, cut, cap, choice = min(ranked)
    dual = read("dual")
    alternatives = []
    for index, rule in enumerate(dual[12:], 12):
        if rule[1] <= 6:
            summary = summarize(daily(rule[6:].reshape(2, 64), valid_days))
            alternatives.append((summary["J_split"], rule[2], index))
    cost, changes, pick = min(alternatives)
    decision = dict(
        epsilon_cap=cap,
        archive_row=choice,
        validation_excess_above_1pp=over,
        dual_row=pick + 1,
        dual_changes=int(changes),
        dual_validation_J=cost,
    )
    (destination / "decisions.json").write_text(json.dumps(decision, indent=2), encoding="utf8")
    print(decision)
    return choice, pick


def bootstrap(frame, destination=OUT):
    rng = np.random.default_rng(20261119)
    records = []
    for period in ["validation", "replay", "stress"]:
        length = len(periods[period])
        blocks = rng.integers(0, length, size=(5000, (length + 6) // 7))
        draws = ((blocks[:, :, None] + np.arange(7)) % length).reshape(5000, -1)[:, :length]
        for first, second in [
            ("time", "count"),
            ("budget", "time"),
            ("dual", "single"),
            ("free", "single"),
            ("two", "single"),
        ]:
            left = frame[(frame.plan == first) & (frame.period == period)]
            right = frame[(frame.plan == second) & (frame.period == period)]
            for metric in [
                "cut",
                "E_time",
                "E_count",
                "E_overlap",
                "am_time",
                "pm_time",
            ]:
                diff = left[metric].to_numpy() - right[metric].to_numpy()
                low, high = np.quantile(diff[draws].mean(axis=1), [0.025, 0.975])
                records.append([period, first, second, metric, diff.mean(), low, high])
    pd.DataFrame(
        records,
        columns=["period", "plan", "reference", "metric", "delta", "low", "high"],
    ).to_csv(destination / "paired_intervals.csv", index=False)


def main(destination=OUT):
    archive = read("archive")
    choice, pick = choose(archive, destination)
    shared = read("shared")
    dual = read("dual")
    plans = dict(
        old_cut=names.cut.to_numpy(),
        old_daily=names.daily.to_numpy(),
        old_peak=names.peak.to_numpy(),
        count=shared[0, 9:],
        time=shared[1, 9:],
        cut=shared[3, 9:],
        budget=archive[choice - 1, 9:],
        single=dual[12, 6:70],
        free=dual[0, 6:].reshape(2, 64),
        two=dual[14, 6:].reshape(2, 64),
        dual=dual[pick, 6:].reshape(2, 64),
    )
    maps = names[["zone", "name"]].copy()
    reference = plans["time"].astype(int)
    for name, plan in plans.items():
        plan = np.atleast_2d(plan).astype(int)
        if len(plan) == 1:
            maps[name] = align(reference, plan[0])
        else:
            work = align(reference, plan[0])
            transform = {int(label): int(new) for label, new in zip(plan[0], work)}
            maps[name + "_work"] = work
            maps[name + "_rest"] = [transform[label] for label in plan[1]]
    maps.to_csv(destination / "districts.csv", index=False, encoding="utf-8-sig")
    summary = []
    records = []
    subsets = []
    calendar = []
    for period, days in periods.items():
        for name, plan in plans.items():
            data = daily(plan, days)
            data["plan"] = name
            data["period"] = period
            records.append(data)
            summary.append(dict(period=period, plan=name, **summarize(data)))
            for flag, group in data.groupby("weekend"):
                subsets.append(dict(period=period, plan=name, weekend=flag, **summarize(group)))
            for month, group in data.groupby(data.date // 100):
                calendar.append(dict(month=month, plan=name, **summarize(group)))
    frame = pd.concat(records, ignore_index=True)
    frame.to_csv(destination / "daily.csv", index=False)
    bootstrap(frame, destination)
    for filename, table in [
        ("comparison", summary),
        ("by_type", subsets),
        ("monthly", calendar),
    ]:
        pd.DataFrame(table).to_csv(destination / (filename + ".csv"), index=False)
    modes = dict(enumerate(frontier(archive), 1))
    for key, candidates in [
        ("frontier", modes.items()),
        ("budget", [(cap, int(number) - 1) for cap, number, cut in read("limits")]),
    ]:
        records = []
        for tag, index in candidates:
            info = dict(level=tag, row=index + 1, feasible=index >= 0)
            if index >= 0:
                for period, days in periods.items():
                    score = summarize(daily(archive[index, 9:], days))
                    for metric in ["cut", "E_time", "border"]:
                        info[period + "_" + metric] = score[metric]
            records.append(info)
        pd.DataFrame(records).to_csv(destination / (key + ".csv"), index=False)
    records = []
    for index, rule in enumerate(dual):
        plan = rule[6:].reshape(2, 64)
        changed = plan[0] != plan[1]
        info = dict(
            row=index + 1,
            eta=rule[0],
            cap=int(rule[1]),
            changed=int(rule[2]),
            penalized=rule[4],
            zones=" ".join(map(str, names.zone[changed])),
        )
        for period, days in periods.items():
            score = summarize(daily(plan, days))
            if period == "train":
                close(score["J_split"], rule[3])
            for metric in ["cut", "E_time", "border", "J_split", "E_overlap"]:
                info[period + "_" + metric] = score[metric]
            info[period + "_volume"] = loads[days, 0][:, changed].sum() / valid[days].sum()
        records.append(info)
    pd.DataFrame(records).to_csv(destination / "switching.csv", index=False)
    trials = []
    for row in shared:
        trials.append(("shared", int(row[0]), 123, 4, int(row[7]), row))
    for index, (length, classes) in enumerate(
        [(7, 4), (14, 4), (30, 4), (60, 4), (123, 3), (123, 5)], 1
    ):
        trials.append(("scale", index, length, classes, 0, read("scale" + str(index))[0]))
    trials.append(("scale", 7, 123, 4, 0, read("static")[1]))
    records = []
    for series, tag, length, classes, number, row in trials:
        group = row[-64:].astype(int)
        info = dict(
            series=series,
            setting=tag,
            length=length,
            K=classes,
            row=number,
            risk=row[1],
            beta=row[2],
            gamma=row[3],
            basis="count" if row[4] == 1 else "time",
            tol=row[5],
            changed=(reference != align(reference, group)).sum() if classes == 4 else None,
        )
        for period, days in periods.items():
            if period == "train":
                days = days[-length:]
            score = summarize(daily(group, days))
            for metric in ["cut", "worst_cut", "E_time", "E_count", "border", "J"]:
                info[period + "_" + metric] = score[metric]
            actual = loads[days][:, [1, 3, 5]] @ np.eye(classes)[group - 1]
            drift = abs(actual / actual.sum(axis=-1, keepdims=True) - 1 / classes).max(axis=-1)
            info[period + "_E_at_tol"] = np.maximum(drift - row[5], 0).mean()
        records.append(info)
    pd.DataFrame(records).to_csv(destination / "sensitivity.csv", index=False)
    pd.DataFrame(
        [
            dict(
                period=key,
                days=len(days),
                raw=raw[days].sum(),
                valid=valid[days].sum(),
                pairs=flows[days, 0].sum() - np.trace(flows[days, 0], axis1=1, axis2=2).sum(),
                mean_minutes=loads[days, 1].sum() / valid[days].sum() / 60,
            )
            for key, days in periods.items()
        ]
    ).to_csv(destination / "sample.csv", index=False)
    print("Frontier", len(modes), "EVALUATED")


if __name__ == "__main__":
    main()
