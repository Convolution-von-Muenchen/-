# 结果表与求解快照

`train`、`validation`、`replay`、`stress` 依次表示训练、验证、回放和压力测试。比例均以小数存储，乘 100 得到百分数或百分点。评分和越界均为越低越好。

| 文件 | 一行代表什么 |
| --- | --- |
| [sample.csv](sample.csv) | 一个阶段的天数、时长筛选前后订单及跨区指标分母 |
| [districts.csv](districts.csv) | 一个原始区的名称和各方案对齐后的组号 |
| [comparison.csv](comparison.csv) | 方案与阶段的组合，含跨区、越界、分位数及评分 |
| [daily.csv](daily.csv) · [monthly.csv](monthly.csv) · [by_type.csv](by_type.csv) | 按日、按月以及平日和周末分解的评价 |
| [frontier.csv](frontier.csv) · [budget.csv](budget.csv) | 一个非支配点或一个训练预算下的最优候选 |
| [switching.csv](switching.csv) | 一档切换惩罚或换区上限，包括变化区域和负载比例 |
| [sensitivity.csv](sensitivity.csv) | 一组参数。`shared` 为公共库重排，`scale` 为改变训练天数或组数后用单点搜索重训 |
| [exact.csv](exact.csv) | 一个子图和一个权重下的各阶段目标与相对误差 |
| [paired_intervals.csv](paired_intervals.csv) | 同日配对的方案差及区间，差值方向为 `plan - reference` |
| [drift.csv](drift.csv) | 早高峰份额的变化及订单分布和单程时长的对称分解 |
| [rolling.csv](rolling.csv) | 一个回测月、负载口径与更新方式的组合 |
| [decisions.json](decisions.json) | 验证选定的越界预算、候选行号与双图编号 |

## 方案和符号

- `old_cut`、`old_daily`、`old_peak` 为早期 R4、R12、R17 边界，用新版相同订单重新打分。
- `count`、`time`、`cut`、`budget` 为订单图、时长图、只优化日均跨区的图、验证期选出的预算图。
- `single`、`two`、`dual`、`free` 为双图模型中的同图、最多换两区、验证选定、无上限方案。`work` 和 `rest` 代表平日、周末。本次 `single` 与 `time` 恰好选中相同的边界。
- `E_count`、`E_time`、`E_overlap` 分别按订单、完整载客秒数和高峰重叠秒数计算越界。`daily.csv` 内的 `count`、`time`、`am_*`、`pm_*` 记录越界幅度，原始负载在 [loads.txt](../data/loads.txt)。
- `J_split` 按星期类型分别计算最坏日，`J` 取所有日期中的最坏日。`risk` 对应 λ，`E_at_tol` 使用该行训练时的容忍度，`E_time` 统一按 `0.2/K` 评价。

## 数值文件

[solver/](solver/) 有 28 个北太天元输出文件。每个文件为小端双精度，开头两个数是行数与列数，随后按行存储。可在仓库根目录读取。

```python
from manhattan.verify import read

archive = read("archive")
print(archive.shape)  # (22466, 73)
```

`archive.bin` 前 9 列依次为日均跨区、最坏日跨区、邻接切断、订单越界和 5 种容忍度下的时长越界，后 64 列为组号。预算表中的 `row` 从 1 起算，0 表示未找到可行解。切换表的 `row` 单独引用 `dual.bin`。
