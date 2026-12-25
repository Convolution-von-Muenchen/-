# 从下载到复现

期末报告的完整核验和北太天元运行顺序见[报告说明](../reports/README.md)。以下第 1 至 3 节介绍早期实验与候选库，2025 年选图与 2026 年回放另见[扩展步骤](../extensions/REPRODUCE.md)。默认从仓库根目录执行。

| 目的 | 必要条件 | 是否改变受版本管理的文件 |
| --- | --- | --- |
| 阅读报告和操作地图 | PDF 阅读器与浏览器 | 否 |
| 检查现有研究数字 | Python 3.12 和 [依赖清单](../requirements.txt) | 否 |
| 从聚合矩阵重新求解 | 北太天元，后处理使用 Python | 是，更新 `results/`、图表和地图 |

## 1. 建立独立环境

```sh
git clone https://github.com/Convolution-von-Muenchen/-.git manhattan-partition
cd manhattan-partition
python -m venv .venv
```

Windows PowerShell 运行 `.\.venv\Scripts\Activate.ps1`。macOS 或 Linux 运行 `source .venv/bin/activate`。也可直接用虚拟环境中的 Python 解释器替换下文的 `python`。

```sh
python -m pip install --no-cache-dir -r requirements.txt
python -m pip check
python -m unittest discover -s tests -v
python -m manhattan verify
```

单元测试覆盖组号对齐、连通划分、越界预算、非支配点、时间切分、行程分母、离线演示和下载校验。`verify` 临时重算所有结果表，比较数值与选图决策，再按报告精度核对关键数字。末行应为 `REPORT_OK`。请使用正常模式运行 Python，数值核验用到了断言。

## 2. 重新求解

仓库里的 [data/](../data/) 足够运行全部主实验。北太天元 2025 社区版测试通过。将当前目录设为仓库根目录，在命令窗口运行以下两行。

```matlab
addpath('solver');
partition_manhattan('all');
```

| 入口参数 | 工作 | 写入 `results/solver/` |
| --- | --- | --- |
| `main` | 固定图、权重扫描、预算约束与双图搜索 | `archive`、`static`、`paired`、`shared`、`epsilon`、`limits`、`dual` |
| `rolling` | 其余三个滚动训练窗口 | `roll1_shared` 至 `roll3_shared` |
| `scale` | 训练天数与组数变化 | `scale1` 至 `scale6` |
| `small` | 小图搜索与可行解全集逐一计分 | `small1` 至 `small12` |

`all` 依次执行四项，结束标志是 `SOLVE_OK`。一次完整计算约需数分钟，取决于硬件。与快照对照时先运行 `python -m manhattan verify`，确认差异后再重建。更换求解器或数值库时，特征向量方向、并列排序和搜索路径可能发生变化。保留原快照，优先比较组内关系、硬约束、目标值和选图规则。

## 3. 可选的原始数据重建

```sh
python -m manhattan prepare
```

此步会按 [sources.csv](../data/sources.csv) 下载缺少的 9 个月份到本地 `raw/`，并重建日历、行程矩阵、时长矩阵、小图与全部可行覆盖。建议预留 2 GB 可用空间。已有原始文件可用 `python -m manhattan prepare --raw /path/to/parquet` 指定目录，文件名须与清单相同。发现校验值不一致时，检查数据版本后再决定是否单独研究新版。

区划、位置编号、质心、邻接和旧图标签随库提供。`verify` 从区界独立复核质心及全部 2,016 对潜在邻接关系。旧图标签可从[前期实验](../experiments/)追溯。重建聚合数据之后按第 2 节求解。

## 4. 生成表格、演示和报告

```sh
python -m manhattan rebuild
python -m manhattan verify
```

`rebuild` 根据当前求解记录更新结果、报告插图和地图。只更新网页可以使用 `python -m manhattan demo`。演示把全部几何轮廓和回放数据内嵌在 [index.html](../demo/index.html) 中。绘图使用微软雅黑或 Noto Sans CJK SC，缺少中文字体时请先安装字体再重绘。

早期研究数字由 [check_report.py](../manhattan/check_report.py) 核验。期末报告中的六张正文表和三幅图由 [paper.py](../manhattan/paper.py) 生成。更换月份或模型后需重新解释数字。重排使用 Windows 中文字体以及带 ctex 的 XeLaTeX。附录分工与首页署名见[本地署名说明](../reports/README.md#仅在本地补署名)。

```sh
python -m extensions.verify
python -m manhattan.paper
python -m manhattan.paper --check
cd reports
xelatex -halt-on-error -interaction=nonstopmode -jobname=research study.tex
xelatex -halt-on-error -interaction=nonstopmode -jobname=research study.tex
```

持续集成只使用仓库中的聚合输入和求解快照，没有在云端安装北太天元或下载原始社交网络。完整数值求解须在具备北太天元的环境中另行运行。
