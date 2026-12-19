"""Generate the research figures and named zone lookup. Use a Chinese font."""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapefile
from matplotlib.collections import PolyCollection
from matplotlib.ticker import PercentFormatter
from shapely.geometry import shape

from .paths import BINARY, DATA, FIGURES, OUT

ink = "#17344A"
muted = "#4C6476"
ocean = "#2057A0"
teal = "#00776B"
rust = "#BA5024"
light = "#D2DFE4"
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "font.sans-serif": ["Microsoft YaHei", "Noto Sans CJK SC", "DejaVu Sans"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": light,
        "xtick.color": muted,
        "ytick.color": muted,
        "text.color": ink,
        "axes.labelcolor": ink,
        "axes.titlecolor": ink,
        "axes.titleweight": "bold",
        "axes.titlepad": 11,
        "axes.titlelocation": "left",
        "font.size": 11,
        "axes.unicode_minus": False,
        "legend.frameon": False,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    }
)


def table(name):
    return pd.read_csv(OUT / (name + ".csv"))


def outlines():
    with shapefile.Reader(str(DATA / "taxi_zones.zip")) as reader:
        return {
            row.record.LocationID: shape(row.shape.__geo_interface__)
            for row in reader.iterShapeRecords()
        }


def export(figure, name):
    figure.savefig(FIGURES / (name + ".png"), dpi=260, bbox_inches="tight", pad_inches=0.06)
    plt.close(figure)


def maps():
    regions = table("districts").set_index("zone")
    shapes = outlines()
    colors = ["#117B70", "#D68A18", "#4168AA", "#915793"]
    figure, axes = plt.subplots(1, 4, figsize=(10.3, 3.64), layout="constrained")
    for axis, key, title in zip(
        axes,
        ["count", "time", "dual_work", "dual_rest"],
        ["订单单图", "时长单图", "双图 · 周一至五", "双图 · 周末"],
    ):
        polys, fill, boundaries = [], [], []
        for zone, record in regions.iterrows():
            location = shapes[zone]
            for part in getattr(location, "geoms", [location]):
                points = np.asarray(part.exterior.coords)
                polys.append(points)
                fill.append(colors[record[key] - 1])
                if key.startswith("dual") and record.dual_work != record.dual_rest:
                    boundaries.append(points)
        axis.add_collection(
            PolyCollection(polys, facecolors=fill, edgecolors="white", linewidths=0.65)
        )
        if boundaries:
            axis.add_collection(
                PolyCollection(
                    boundaries,
                    facecolors="none",
                    edgecolors=ink,
                    linewidths=1.35,
                    hatch="////",
                )
            )
        axis.autoscale_view()
        axis.set_aspect("equal")
        axis.set_axis_off()
        axis.margins(0.02)
        axis.set_title(title, loc="center", fontsize=13)
    export(figure, "maps")


def curve():
    data = table("frontier")
    limits = table("budget").query("feasible == True").drop_duplicates("row")
    figure, axes = plt.subplots(1, 2, figsize=(10.4, 3.36), layout="constrained")
    for axis in axes:
        axis.grid(axis="y", alpha=0.45, color=light)
        axis.set_axisbelow(True)
        axis.yaxis.set_major_formatter(PercentFormatter(100, 0))
        axis.set_xlabel("平均时长越界（百分点）")
    axis = axes[0]
    axis.set_title(f"训练期  /  {len(data)} 个非支配点")
    archive = np.fromfile(BINARY / "archive.bin", "<f8")[2:].reshape(-1, 73)
    axis.scatter(archive[:, 6] * 100, archive[:, 0] * 100, s=4, color="#D8E3E8", alpha=0.45)
    axis.set(xlim=(-0.18, 6.18), ylim=(53, 67.5), ylabel="日均跨区占比")
    axis.step(data.train_E_time * 100, data.train_cut * 100, where="post", lw=1.6, color=teal)
    axis.scatter(data.train_E_time * 100, data.train_cut * 100, s=10, color=teal)
    axis = axes[1]
    axis.set_title("同一批预算方案  /  1—2 月回放")
    axis.scatter(
        limits.train_E_time * 100,
        limits.train_cut * 100,
        marker="o",
        s=34,
        facecolor="none",
        edgecolor=teal,
        label="训练",
    )
    for row in limits.itertuples():
        axis.plot(
            [row.train_E_time * 100, row.replay_E_time * 100],
            [row.train_cut * 100, row.replay_cut * 100],
            color="#92AEB9",
            lw=1,
            zorder=1,
        )
    axis.scatter(
        limits.replay_E_time * 100,
        limits.replay_cut * 100,
        s=30,
        color=rust,
        label="回放",
    )
    axis.legend()
    for axis, stage in zip(axes, ["train", "replay"]):
        point = limits[limits.level == 0.01].iloc[0]
        coord = (point[stage + "_E_time"] * 100, point[stage + "_cut"] * 100)
        axis.scatter(*coord, s=120, color=ink, marker="*", zorder=5)
        axis.annotate(
            "预算 1 点",
            xy=coord,
            xytext=(35, 34),
            textcoords="offset points",
            arrowprops=dict(arrowstyle="->", color=ink),
        )
    export(figure, "frontier")


def temporal():
    data = table("monthly")
    figure, axes = plt.subplots(
        1,
        2,
        figsize=(10.4, 3.09),
        layout="constrained",
        gridspec_kw={"width_ratios": [1.45, 1]},
    )
    axis = axes[0]
    for name, title, color in [
        ("count", "订单", teal),
        ("time", "时长", rust),
        ("budget", "预算", ocean),
    ]:
        selected = data[data.plan == name]
        axis.plot(
            np.arange(9),
            100 * selected.E_time,
            color=color,
            marker="o",
            ms=4,
            label=title,
        )
    axis.axvspan(3.5, 5.5, facecolor="#EFF3F5", zorder=-1)
    axis.axvspan(7.5, 8.4, facecolor="#FAEDE7", zorder=-1)
    axis.set_xticks(np.arange(9), ["7月", "8", "9", "10", "11", "12", "1月", "2", "3"])
    axis.set_xlim(-0.3, 8.4)
    axis.legend(ncol=3, loc="upper left", handlelength=1.2, columnspacing=1)
    axis.set_title("逐月平均越界  /  用时长评价三套固定分区")
    axis.set_ylabel("百分点")
    axis = axes[1]
    axis.set_title("1—2 月  /  分时段越界")
    comparison = table("comparison").query("period=='replay'").set_index("plan")
    for offset, name, title, color in [
        (-0.19, "count", "订单", teal),
        (0.19, "time", "时长", rust),
    ]:
        values = (
            comparison.loc[name, ["time_mean", "am_time_mean", "pm_time_mean"]].to_numpy(float)
            * 100
        )
        bars = axis.bar(np.arange(3) + offset, values, width=0.35, color=color, label=title)
        axis.bar_label(bars, fmt="%.2f", fontsize=10, padding=2)
    axis.set_xticks([0, 1, 2], ["全天", "早高峰", "晚高峰"])
    axis.set_ylim(0, 3.3)
    for axis in axes:
        axis.set_axisbelow(True)
        axis.grid(axis="y", color=light, alpha=0.6)
    export(figure, "temporal")


def precision():
    data = table("exact")
    figure, axes = plt.subplots(1, 2, figsize=(10.4, 3), layout="constrained")
    axis = axes[0]
    for row in data.itertuples():
        axis.plot(
            np.arange(4),
            np.array([row.initial_gap, row.single_gap, row.pair_gap, row.multi_gap]) * 100,
            color="#B7CBD2",
            lw=1.1,
            alpha=0.8,
        )
    means = data.filter(like="_gap").mean().to_numpy() * 100
    axis.plot(np.arange(4), means, color=teal, marker="o", lw=2.8)
    axis.set_xticks(np.arange(4), ["初始", "单点", "两点", "多起点"])
    axis.set_ylabel("相对最优误差（%）")
    axis.set_title("36 次对照  /  深色线为平均误差")
    axis = axes[1]
    for gamma, color, marker in [(0, teal, "o"), (3, ocean, "s"), (10, rust, "^")]:
        section = data[data.gamma == gamma]
        axis.scatter(
            section["case"],
            section.multi_gap * 100,
            s=40,
            color=color,
            marker=marker,
            label=f"γ = {gamma}",
        )
    axis.set_xticks([1, 3, 5, 7, 9, 11, 12])
    axis.set_xlabel("实例编号（1—6 为 12 个区，7—12 为 14 个区）", fontsize=10)
    axis.legend(loc="upper left", fontsize=10)
    axis.set_title(f"多起点搜索  /  仍有 {(data.multi_gap >= 1e-10).sum()} 次未达最优")
    for axis in axes:
        axis.grid(axis="y", color=light, alpha=0.6)
        axis.set_axisbelow(True)
    export(figure, "exact")


def main():
    FIGURES.mkdir(exist_ok=True)
    maps()
    temporal()
    curve()
    precision()


if __name__ == "__main__":
    main()
