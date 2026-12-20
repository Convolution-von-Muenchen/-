"""Bundle five feasible maps and their frozen monthly components for offline teaching."""

import json

import numpy as np
import pandas as pd

from manhattan.figures import outlines

from .prepare import BASE, INPUT, OUTPUT
from .replay import evaluate


def payload():
    frame = pd.read_csv(OUTPUT / "assignments.csv")
    original = frame.archive.to_numpy()
    fixed = frame.expanded.to_numpy()
    groups = [original]
    for zones in [[161], [236], [161, 236]]:
        groups.append(np.where(frame.zone.isin(zones), fixed, original))
    groups = np.array([*groups, fixed])
    values = []
    for filename, start in [("taxi", 366), ("taxi_2026", 0)]:
        with np.load(INPUT / (filename + ".npz")) as data:
            tables = [data[key][start:] for key in ("load", "od", "days")]
        scores = evaluate(groups, *tables)
        values.append(scores[:, :, :4].mean(axis=1))
    np.testing.assert_allclose(
        values[0][:4],
        pd.read_csv(OUTPUT / "exchange.csv")[["cut", "worst", "border", "E"]],
        rtol=0,
        atol=1e-12,
    )
    shapes = outlines()
    outlines2d = []
    for index, zone in enumerate(frame.zone):
        shape = shapes[zone].simplify(40, preserve_topology=True)
        for part in getattr(shape, "geoms", [shape]):
            outlines2d.append((index, np.asarray(part.exterior.coords)))
    coords = np.vstack([path for _, path in outlines2d])
    offset = np.array([coords[:, 0].min(), coords[:, 1].max()])
    factor = 500 / np.ptp(coords[:, 1])
    paths = []
    for index, path in outlines2d:
        screen = (path - offset) * [factor, -factor] + 8
        d = "M" + " ".join(f"{x:.1f},{y:.1f}" for x, y in screen) + "Z"
        paths.append([index, d])
    return dict(
        zones=frame.zone.tolist(),
        names=frame.name.tolist(),
        groups=groups.tolist(),
        widths=round(np.ptp(coords[:, 0]) * factor) + 16,
        paths=paths,
        stats=np.array(values).round(12).tolist(),
    )


def main():
    source = (BASE / "template.html").read_text(encoding="utf8")
    data = json.dumps(payload(), separators=(",", ":"), allow_nan=False).replace("</", "<\\/")
    (BASE / "exchange.html").write_text(source.replace("__PAYLOAD__", data), encoding="utf8")


if __name__ == "__main__":
    main()
