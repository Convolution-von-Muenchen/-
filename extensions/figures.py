"""Rebuild two compact figures for the extension report."""

import numpy as np
import pandas as pd

from manhattan.figures import PolyCollection, ink, light, muted, ocean, outlines, plt, rust, teal

from .prepare import BASE, OUTPUT

DESTINATION = BASE / "figures"


def save(figure, name):
    DESTINATION.mkdir(exist_ok=True)
    figure.savefig(DESTINATION / (name + ".png"), dpi=180, bbox_inches="tight", pad_inches=0.16)
    plt.close(figure)


def maps():
    rows = pd.read_csv(OUTPUT / "assignments.csv")
    shapes = outlines()
    colors = [teal, "#D68A18", "#4168AA", "#915793"]
    data = pd.read_csv(OUTPUT / "taxi_2026.csv")
    figure = plt.figure(figsize=(12, 4.7))
    figure.text(
        0.01, 0.96, "只改五个区，新固定图在十个月里都得分更低", fontsize=18, fontweight="bold"
    )
    figure.text(
        0.01,
        0.885,
        "2025 年拟合边界   /   2026 年 1—10 月回放   /   斜线表示换组的原始区",
        color=muted,
    )
    for i, (key, title) in enumerate(
        [("archive", "旧库固定图"), ("expanded", "两区联调后的固定图")]
    ):
        axis = figure.add_axes([0.01 + i * 0.21, 0.07, 0.195, 0.71])
        patches, fill, marks = [], [], []
        for row in rows.itertuples():
            shape = shapes[row.zone]
            for part in getattr(shape, "geoms", [shape]):
                polygon = np.asarray(part.exterior.coords)
                patches.append(polygon)
                fill.append(colors[getattr(row, key) - 1])
                if row.archive != row.expanded:
                    marks.append(polygon)
        axis.add_collection(
            PolyCollection(patches, facecolors=fill, edgecolors="white", linewidths=0.55)
        )
        axis.add_collection(
            PolyCollection(marks, facecolors="none", edgecolors=ink, linewidths=1, hatch="////")
        )
        axis.autoscale_view()
        axis.set_aspect("equal")
        axis.set_axis_off()
        axis.set_title(title, loc="center", fontsize=12)
    axis = figure.add_axes([0.49, 0.205, 0.50, 0.545])
    x = np.arange(1, 11)
    axis.grid(axis="y", color=light, alpha=0.7)
    axis.set_axisbelow(True)
    for lib, mode, name, color, style in [
        ("archive", "fixed", "旧库固定", rust, "o-"),
        ("archive", "rolling", "旧库滚动", ocean, "s--"),
        ("expanded", "fixed", "联调固定", teal, "o-"),
    ]:
        series = data[(data.library == lib) & (data["mode"] == mode)].score
        axis.plot(x, series, style, color=color, label=name, lw=2, markersize=5)
    axis.set_xticks(x, [str(i) + " 月" for i in x], fontsize=9)
    axis.set_yticks(np.arange(71, 79) / 100)
    axis.set_ylim(0.71, 0.78)
    axis.set_title("月度综合得分（含切换成本，越低越好）", fontsize=12, pad=16)
    axis.legend(loc="upper center", bbox_to_anchor=(0.5, -0.13), ncol=3, fontsize=10)
    save(figure, "manhattan")


def bike():
    contrast = pd.read_csv(OUTPUT / "bike_contrast.csv")
    subset = contrast[(contrast.year == 2026) & (contrast["sample"] == "expanded")].set_index(
        "metric"
    )
    figure = plt.figure(figsize=(11.7, 4.5))
    figure.text(
        0.02,
        0.96,
        "分时划区能减少多少调拨？答案取决于站点范围和库存缓冲",
        fontsize=17,
        fontweight="bold",
    )
    figure.text(
        0.02,
        0.88,
        "2024 年冻结边界   /   2026 年 1—10 月回放   /   比较跨组骑行最少和三小时净流量最小的两套分区",
        color=muted,
    )
    axis = figure.add_axes([0.055, 0.20, 0.405, 0.53])
    slots = subset.loc[["b0", "b5", "b15", "b30", "unlimited"]]
    x = np.arange(5)
    for field, name, color, direction in [
        ("cross_policy", "跨组最少", ocean, -1),
        ("slot_policy", "三小时净流量最小", teal, 1),
    ]:
        values = slots[field] * 1000 / slots.rides
        bars = axis.bar(x + direction * 0.19, values, color=color, width=0.35, label=name)
        axis.bar_label(bars, fmt="%.1f", padding=3, fontsize=9, color=color)
    axis.set_xticks(x, ["0 辆", "5 辆", "15 辆", "30 辆", "不限"])
    axis.set_ylim(0, 69)
    axis.set_title("扩展站点   /   每千次骑行的最低调拨辆次", fontsize=12, pad=15)
    axis.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.15), fontsize=10)
    axis = figure.add_axes([0.60, 0.20, 0.37, 0.53])
    measures = ["b0", "b15", "myopic15", "fleet"]
    for sample, name, color, direction in [
        ("core", "固定 83 站", ocean, 1),
        ("expanded", "扩展站点", teal, -1),
    ]:
        rows = (
            contrast[(contrast.year == 2026) & (contrast["sample"] == sample)]
            .set_index("metric")
            .loc[measures]
        )
        delta = rows.reduction.to_numpy()
        y = np.arange(3, -1, -1) + 0.14 * direction
        widths = np.array([delta - rows.p025, rows.p975 - delta]) * 100
        axis.errorbar(
            delta * 100, y, xerr=widths, fmt="o", capsize=3, color=color, markersize=6, label=name
        )
    axis.set_yticks(np.arange(3, -1, -1), ["无缓冲", "15 辆最优", "15 辆逐时", "日初车辆"])
    axis.set_xticks(np.arange(0, 51, 10), [str(i) + "%" for i in range(0, 51, 10)])
    axis.set_ylim(-0.5, 3.5)
    axis.set_xlim(0, 55)
    axis.grid(axis="x", color=light)
    axis.set_axisbelow(True)
    axis.set_title("相对降幅   /   横线为七日块重采样范围", fontsize=12, pad=15)
    axis.legend(ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.15), fontsize=10)
    save(figure, "inventory")


if __name__ == "__main__":
    maps()
    bike()
