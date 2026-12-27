# 曼哈顿出租车运营分区

**Manhattan Graph Partitioning** · 以地理连通为硬约束，比较跨区行程与分时工作负担。

[![Verify research](https://github.com/Convolution-von-Muenchen/-/actions/workflows/verify.yml/badge.svg)](https://github.com/Convolution-von-Muenchen/-/actions/workflows/verify.yml)
[期末报告 PDF](reports/research.pdf) · [三分钟展示视频](presentation/README.md) · [独立核验记录](docs/verification.md) · [排版源文件与署名说明](reports/README.md) · [下载两区对调演示](https://github.com/Convolution-von-Muenchen/-/raw/refs/heads/main/extensions/exchange.html) · [复现实验](docs/reproduce.md) · [方法与指标](docs/methods.md) · [English](docs/english.md)

假设四支团队分别监测曼哈顿的出租车需求。每组负责一片相连的区域，理想情况下承担约四分之一的工作。**当移动任何一个区都会使得分变差时，同时调整两个区能否找到更好的边界？**

![原库最优图与联调后的固定图。斜线标出换组的五个区。](reports/figures/paper-districts.png)

> **复现报告第 4 页**　下载 [exchange.html](extensions/exchange.html) 后离线打开。保持 2025 年和权重 3，依次选择「只移 161」「只移 236」「两区对调」。将权重调到 1，再观察只移 236 区的得分变化。

## 期末报告　单区搜索为什么会卡住

我们用 2024 年 1 月至 2026 年 10 月的 **109,227,109 条有效行程**重新检验早期研究的分区算法。2025 年训练时，从原库最佳图出发，32 种可行的单区移动全部无法降分。493 种双区调整中，只有互换 Midtown Center 与 Upper East Side North 能降分。

三步搜索共改动 5 区。2026 年 1—10 月回放中，新固定图每月综合得分都比旧库固定图低，平均时长越界从 **1.38 降至 0.83 个百分点**。早高峰改善最明显，晚高峰平均越界幅度却增加了。

[阅读扩展研究](extensions/README.md) · [下载离线两区对调实验](https://github.com/Convolution-von-Muenchen/-/raw/refs/heads/main/extensions/exchange.html) · [重建与复核](extensions/REPRODUCE.md)

在 Windows x64、北太天元 2026 Update 1 上，[FlowCut](plugins/FlowCut/README.md) 复用分区统计量，[FastMatrixIO](plugins/FastMatrixIO/README.md) 并行读取文本矩阵。六组同机配对测试中，2025 年固定分区的平均求解时间由 15.1098 秒降至 0.2877 秒，四轮分组一致。该计时从读取矩阵到写出结果，不含软件启动、数据导出和次年回放。[查看计时原始记录和核验范围](plugins/FastMatrixIO/benchmarks/README.md)。

扩展研究还用共享单车检验了减少跨组骑行能否减少车辆调拨，并用校园接触网络检验了矩阵指数的截断误差。这两项补充实验由扩展研究单独记录。

## 原研究发现

[早期报告存档](https://github.com/Convolution-von-Muenchen/-/blob/a3e496701eb33456e2328b6ccbdb9de4523a03bd/reports/research.pdf) · [早期分时交互地图](demo/index.html)

我们使用 [NYC TLC 黄色出租车记录](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)中的 **50,085,053 条有效行程**，覆盖 275 天、64 个原始区和 138 对地理邻区。所有方案在同一批有效订单上比较。下表是 2020 年 1—2 月共 60 天的历史回放。

| 方案 | 日均跨区占比 | 平均时长越界 ↓ | 早高峰越界 | 晚高峰越界 |
| --- | ---: | ---: | ---: | ---: |
| 固定订单图 | 56.94% | **0.75 点** | 14 天 | 22 天 |
| 固定时长图 | 57.18% | 1.42 点 | 59 天 | 35 天 |
| 1 点预算图 | **55.95%** | 1.37 点 | 43 天 | 28 天 |
| 周末换 2 区 | 57.22% | 1.19 点 | 59 天 | **16 天** |
| 周末换 4 区 | 57.30% | 1.11 点 | 59 天 | 18 天 |

“点”表示百分点。对每个日期和窗口，取四组中偏离 20%–30% 目标区间最大的幅度，再对全天、早晚高峰和日期等权平均。跨区占比只计核心区内起终点原始区不同的订单。[核对原表](results/comparison.csv) · [查看逐日记录](results/daily.csv)

- **固定图会失效。** 时长图在训练期优于订单图，冬季却出现反转。北部组早高峰载客份额从 29.31% 升至 32.68%。[变化分解](results/drift.csv)
- **更严格的均衡有代价。** 在候选库内，把训练越界上限从 1 点收紧到 0.1 点，最低日均跨区占比从 57.02% 增至 64.60%。[预算扫描](results/budget.csv)
- **周末调整要看具体班次。** 相对同一目标的固定时长图，换两个区能把晚高峰越界从 35 天降至 16 天，但早高峰仍有 59 天越界。[切换成本](results/switching.csv)

![训练候选中的非支配点与同一方案在回放期的变化](reports/figures/frontier.png)

## 数值方法

[北太天元主程序](solver/partition_manhattan.m)通过 12 个地理投影与 9 个谱排序生成连通初解，再进行单点移动、两点联调和多起点搜索。主实验消除组号重复后得到 **22,283 张候选地图**，其中有 44 个非支配目标点。

为了量化搜索误差，我们在 12 个真实子图上枚举 1,919 个可行分区，分别测试 3 组均衡权重。[36 次对照](results/exact.csv)中，单点搜索平均相对误差为 5.74%，多起点搜索为 **0.92%**，29 次达到精确最优。最难的一次仍有 14.29% 的误差。小图结果无法给出 64 区问题的误差上界。

## 快速复核

在 Python 3.12 的独立环境中，从仓库根目录运行以下命令。安装依赖后即可离线复核，仓库已包含数值输入和北太天元求解记录。

```sh
git clone https://github.com/Convolution-von-Muenchen/-.git manhattan-partition
cd manhattan-partition
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m manhattan verify
python -m extensions.verify
python -m manhattan.paper --check
```

最后三条命令分别核验早期研究的 14 张表、扩展回放与期末报告表格。成功标志依次为 `REPORT_OK`、`EXTENSIONS_OK` 和 `PAPER_OK`。如需从头求解，在北太天元中将当前目录切换到仓库根目录，执行以下两行。

```matlab
addpath('solver');
partition_manhattan('all');
```

出现 `SOLVE_OK` 后，按[期末报告复现步骤](reports/README.md)继续执行 2025 年的完整邻域搜索。数据准备及早期回放见[从原始数据复现](docs/reproduce.md)。

## 仓库导航

| 位置 | 内容 |
| --- | --- |
| [solver/](solver/) · [manhattan/](manhattan/) | 北太天元数值求解，Python 数据处理、独立核验及图表 |
| [data/](data/) · [results/](results/) | 聚合输入、求解快照、14 张结果表和选图记录 |
| [reports/](reports/) · [demo/](demo/) | 六页正文、三页附录、排版源文件和单文件地图 |
| [extensions/](extensions/) | 2024—2026 年出租车与单车回放、校园预测、两区交换演示及复现程序 |
| [presentation/](presentation/) | 三分钟展示视频，内嵌中文字幕，附内容索引 |
| [FlowCut](plugins/FlowCut/) · [FastMatrixIO](plugins/FastMatrixIO/) | 可选的北太天元插件源码、构建说明、正确性测试和计时记录 |
| [experiments/](experiments/) | 组员原始六种搜索算法、全市地理实验、第一版连通分区及社交网络研究 |
| [tests/](tests/) · [贡献指南](CONTRIBUTING.md) | 自动测试、复核流程和贡献要求 |

## 范围、引用与授权

团队、换组预算和容忍度是研究假设。数据缺少空驶、候客和司机供给信息，历史分区差异不能直接换算成实际节省的成本。1—2 月在前期探索中已查看，3 月单列为需求突变压力测试。

新增原创代码采用 [MIT 许可](LICENSE)。组员原作、报告、研究数据和第三方材料另见[授权边界与数据来源](NOTICE.md)。引用时请注明 [项目](CITATION.cff)、具体提交号及原数据提供方。
