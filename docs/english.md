# Connected taxi districts in Manhattan

[中文](../README.md) · [Research report in Chinese](../reports/research.pdf) · [Offline demo](../demo/index.html) · [Data sources and licensing](../NOTICE.md)

How would four equally sized teams divide the city if they wanted contiguous territories, balanced work across shifts and fewer cross-team trips? We test this hypothetical planning problem using 50,085,053 eligible yellow taxi trips from July 2019 to March 2020.

The graph contains 64 taxi zones and 138 shared borders. The Baltamatica solver combines spectral and geographic orderings, constrained cuts, single and paired local moves, and multiple starting points. Python checks feasibility and numerical results independently. The search produced 22,283 distinct maps and 44 non-dominated objective points. Of 36 small-graph comparisons, 29 reached the enumerated optimum. The mean relative gap of 0.92% applies to those benchmarks only.

## Final report and follow-up experiments

The [final report](../reports/research.pdf) uses the early candidate library and small-graph benchmarks, fits the boundaries in 2025 and evaluates them on the first ten months of 2026. The six-page main text includes the FlowCut and FastMatrixIO benchmarks. Three appendices cover supplementary checks and references, reproduction, and project roles and tools. The public edition omits personal identifiers. See the [three-minute demonstration with Chinese captions](../presentation/README.md) and [verification record](verification.md).

The [research supplement in Chinese](../extensions/README.md) adds 109,227,109 eligible yellow taxi trips from January 2024 through October 2026. With 2025 training data, no single feasible move improved the best archived map. Exchanging two zones did. After three iterations, the new fixed map beat the archived fixed map in each of ten 2026 replay months on the composite score. Mean excess during the evening peak increased even though the number of violations fell. Try the [offline exchange demo](../extensions/exchange.html) or run `python -m extensions.verify` after installation.

Two other studies compare inventory restoration policies on JC Citi Bike trips and test when a truncated heat kernel preserves the top 100 predicted contacts in a school network. See [reproduction instructions](../extensions/REPRODUCE.md) for the limits of offline verification.

## Replay the result

Download `demo/index.html` and open it locally. The default example is the evening peak of February 11, 2020. In the original time-window plan, team 3 accounted for 29.27% of pickups and 32.35% of occupied seconds. Only the second measure exceeds the target band of 20% to 30%.

In the January–February replay, the count-optimized map had an average time imbalance of 0.75 percentage points, compared with 1.42 for the duration-optimized map. For each day and window, imbalance measures the largest departure outside the target band. The replay months were examined in earlier work. March is a separate stress test. The data cannot establish effects on waiting times or costs.

## Reproduce

Use Python 3.12 in a virtual environment, from the repository root.

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m manhattan verify
python -m extensions.verify
python -m manhattan.paper --check
```

Verification recalculates all 14 tables from the included inputs and solver snapshots in temporary storage. To solve from scratch, run `addpath('solver'); partition_manhattan('all');` in Baltamatica from the repository root. Then use `python -m manhattan rebuild`. Chinese figure labels require Microsoft YaHei or Noto Sans CJK SC. See the [reproduction guide](reproduce.md) and [earlier experiments](../experiments/).

The [MIT license](../LICENSE) applies to newly contributed original code. Earlier team work, third-party data, research results and reports have distinct terms described in [NOTICE](../NOTICE.md).
