"""Draw the geographic diagnostic after check_geography.py. Requires matplotlib and a Chinese font."""
import csv

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.collections import PolyCollection

from check_geography import HERE, polygons

plt.rcParams.update({"font.family": "sans-serif", "font.sans-serif": [
    "Microsoft YaHei", "Noto Sans CJK SC", "SimHei", "DejaVu Sans"
]})
ink = "#142C3D"
muted = "#456175"
teal = "#007467"
colors = ["#007F77", "#5164AC", "#E69226", "#C95464"]
with (HERE / "partitions.csv").open() as source:
    reader = csv.reader(source)
    ids = [int(zone) for zone in next(reader)[3:]]
    groups = {float(row[1]): dict(zip(ids, map(int, row[3:]))) for row in reader if row[2] == "0"}
with (HERE / "scores.csv").open() as source:
    rows = list(csv.DictReader(source))

shapes = polygons()
boundaries = []
zones = []
for zone, region in shapes.items():
    for part in shapely.get_parts(region.simplify(30, preserve_topology=True)):
        if part.geom_type == "Polygon":
            boundaries.append(np.asarray(part.exterior.coords))
            zones.append(zone)

figure = plt.figure(figsize=(15, 8.6), facecolor="#FFFFFF")


def label(horizontal, vertical, message, size, color=ink, weight="normal", align="left"):
    figure.text(horizontal, vertical, message, fontsize=size, color=color, weight=weight,
                ha=align, va="center")


def divider(height):
    figure.add_artist(plt.Line2D([.042, .958], [height, height], transform=figure.transFigure,
                                 color="#CDDAE1", linewidth=.9))


label(.042, .947, "纽约黄色出租车分区   /   地理相邻性试验", 21, weight="bold")
label(.958, .947, "全市样本   ·   240 个出租车区   ·   2019 年 7 月", 12, muted, align="right")
label(.042, .889, "三张地图均取随机种子 0。四色代表四个组，灰色为未纳入的区域。地图下方统计全部 20 次试验。", 12, muted)
divider(.85)
centers = [.19, .5, .81]
for center, beta, title in zip(centers, [0, .1, .5], ["原方案", "轻度地理惩罚", "较强地理惩罚"]):
    accent = teal if beta == .1 else ink
    label(center, .812, f"{title}    β = {beta:g}", 15, accent, "bold", "center")
    axis = figure.add_axes((center - .148, .325, .296, .455))
    fills = [colors[groups[beta][zone]] if zone in groups[beta] else "#DBE2E7" for zone in zones]
    axis.add_collection(PolyCollection(boundaries, facecolors=fills, edgecolors="white", linewidths=.42))
    axis.autoscale_view()
    axis.margins(.01)
    axis.set_aspect("equal")
    axis.set_axis_off()
    sample = [row for row in rows if row["method"] == "kick" and float(row["beta"]) == beta]
    seed = next(row for row in sample if int(row["seed"]) == 0)
    label(center, .301, f"图中四组合计 {seed['components']} 个连通分量", 11, muted, align="center")
    median = {field: np.median([float(row[field]) for row in sample])
              for field in ("components", "split_fraction", "test_mean")}
    label(center, .209, f"{median['components']:g} 片", 18, accent, "bold", "center")
    label(center, .159, f"相邻区分属不同组   {median['split_fraction']:.1%}", 12, ink, align="center")
    label(center, .119, f"测试期日均跨组行程   {median['test_mean']:.2%}", 12, ink, align="center")
divider(.27)
figure.text(.5, .27, "   20 次试验的中位数   ", ha="center", va="center", fontsize=11, color=muted, backgroundcolor="white")
divider(.083)
label(.042, .044, "按 TLC 区界共边超过 1 英尺判定相邻，未计桥隧。固定平衡谱初解与扰动贪心，每次评估 1,600 个候选，λ = 0.5。", 10.5, muted)
label(.958, .044, "数据及边界   NYC TLC", 10.5, muted, align="right")
figure.savefig(HERE / "geography.png", dpi=150)
