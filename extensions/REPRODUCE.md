# 复现 2024—2026 扩展实验

[研究正文](README.md) · [执行顺序和评价计划](PLAN.md) · [授权和引用](../NOTICE.md)

以下命令默认从仓库根目录执行。建议使用 Python 3.12 的独立环境。先安装根目录的固定依赖。为减少并行矩阵运算对小批次计算速度的影响，建议把 OPENBLAS_NUM_THREADS、MKL_NUM_THREADS 和 OMP_NUM_THREADS 设为 1。

## 只用仓库文件复核

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m manhattan verify
python -m extensions.verify
```

原研究和扩展研究通过后分别输出 `REPORT_OK` 和 `EXTENSIONS_OK`。保持 Python 断言启用。扩展检查做以下工作。

1. 从两份出租车聚合文件和原研究的求解快照重建月度评分，重新选图并穷举半径一至三的可行改动。结果写在临时目录，与仓库九张表逐一比较。对选中地图按组内行程反算跨区比例，并检查北太天元每轮地图、目标值和可行邻居数。
2. 重算对调、班次分解及嵌入演示的得分。地图轮廓只用于展示，不参与评分。
3. 检查单车逐日记录的日期覆盖、样本数量、库存下界、缓冲单调性、逐时规则与最优值的关系，重复七日块重采样。用小型问题穷举、网络单纯形和线性规划互相检查。
4. 检查校园各分层计数、选参、泊松尾概率、最大误差与入选分差。用合成图测试有间隔和并列两种情形。

**完整单车优化和校园矩阵求解需要原始来源。** 仓库不存放逐笔骑行、站点流量矩阵、学生关系或个人预测。离线检查不会尝试还原这些数据。

## 从原始来源重建

以下命令会更新对应的结果文件。要保留原快照供比较，可在另一个工作副本执行，再用 `git diff` 查看。用于观测的时间段和取数顺序见[计划](PLAN.md)。全部交通月文件约 2.28 GB，按步骤分别取数，默认缓存到 `raw/extension/`。第一次下载需联网，留意[数据条款](../NOTICE.md)。[初始清单](data/sources.csv)和[后续清单](data/followup.csv)含文件名、HTTPS 地址及 SHA-256。上游换版时停止并检查差异。

### 出租车

```sh
python -m extensions.prepare taxi
python -m extensions.replay
python -m extensions.seeds
```

输入来自 [TLC 的黄色出租车记录](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)。按文件所属当地上车月过滤，起点限 64 个核心区，终点编号 1–265，时长 60–7200 秒。保留区外终点的上车工作量。原始区顺序见 [zones.txt](../data/zones.txt)。

- `taxi.npz` 为 2024—2025 年的 731 天，`taxi_2026.npz` 为 2026 年前 304 天。均包含日期整数 days、形状为天数 × 4 × 64 的 load 和天数 × 64 × 65 的 od。
- load 依次为全天上车量、全天载客秒数、早高峰和晚高峰上车对应的整程秒数。od 前 64 列对应核心区目的地，末列汇总其余编号。
- `seeds` 仅把 2025 年拟合输入导出至 `tmp/`。旧库来自原研究[北太天元快照](../results/solver/)，15%–35% 的训练期容量检查在每次选图前应用。

在北太天元 2025 中将当前目录设为仓库根目录，运行

```matlab
addpath('extensions');
refine();
```

在 Windows x64 上使用北太天元 2026 Update 1 时，可选用 [FlowCut 插件](../plugins/FlowCut/README.md)代替上面的 `refine()`。加载插件、添加 `extensions` 路径后执行 `refine_flowcut(true)`，生成同名的两张核对表。若要保留原脚本输出，先用 `refine_flowcut()` 写入独立文件。

看到 `REFINE_OK` 或 `REFINE_FLOWCUT_OK` 后，确认已生成 `tmp/bt_trace.txt` 和 `tmp/bt_neighborhood.txt`，回到命令行继续。

```sh
python -m extensions.followup --check-baltamatica
python -m extensions.radius
```

没有北太天元时可用 `python -m extensions.followup`。它仍会对照[已归档的四轮记录](data/baltamatica_trace.txt)，每行依次为轮号、可行邻居数、当前月均得分和 64 个组号。加上核对选项还会读取刚生成的 `tmp/bt_trace.txt`。

### 共享单车

```sh
python -m extensions.prepare bikes
python -m extensions.bikes
python -m extensions.bike_followup
python -m extensions.operations
```

输入来自 [Citi Bike JC 月文件](https://citibikenyc.com/system-data)。前两步处理 2024—2025 年，后两步读取后续月份并核对固定边界。站点矩阵仅保存在 `tmp/bikes.npz`。上述命令和出租车预处理均可用 `--raw 目录` 指向已下载的月文件，唯独 `extensions.bikes` 只读本地矩阵，不需要该选项。

日表中 cross、day、slot 三种 policy 对应按跨组骑行、全天净流量、三小时净流量选择的固定地图。列 b0 至 b30 为每组三小时末允许的库存偏差上限，unlimited 只要求日末恢复。hour 和 six 为其他重置频率的零缓冲结果。myopic15 是只看当期的调拨量，fleet 和 pooled 是考虑实际借还时刻时四组和全域共享的日初车辆需求。

### 校园网络

在仓库根目录执行下列命令。原研究预处理器同时准备其余社交对照数据，全部保留在本地。

```sh
cd experiments/study
python prepare.py social
cd ../..
```

原始文件见[早期研究清单](../experiments/study/data/sources.csv)的 contacts.gz 与 school.txt，取自 [SocioPatterns](https://sociopatterns.org/datasets/high-school-contact-and-friendship-networks/)。按当地观测日合并重复记录，图为无向图。北太天元从仓库根目录执行

```matlab
addpath('extensions');
heat_replay();
```

看到 `HEAT_OK` 后执行 `python -m extensions.social --check-baltamatica`。这会读取本地的 `tmp/school_heat.bin`，逐组与 SciPy 矩阵指数比较。不做跨软件核对时运行 `python -m extensions.social`。禁止把这些中间文件纳入版本库。

### 生成研究材料

已有已提交的输入和逐日结果即可运行，不需要重新下载。中文绘图需要微软雅黑或 Noto Sans CJK SC。

```sh
python -m extensions.diagnostics
python -m extensions.figures
python -m extensions.demo
python -m extensions.verify
```

[exchange.html](exchange.html) 是单文件演示，可下载后离线打开。简化的区界来自仓库中的 [TLC 区界包](../data/taxi_zones.zip)。在两种回放时期之间切换只改变评价数据，不会重新选择地图。
