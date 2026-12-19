# 数值输入

原始区编号以 [zones.txt](zones.txt) 的顺序为准。文本矩阵以空格分隔，数值索引从 1 开始。研究区取曼哈顿 66 个原始区的最大地理连通分量，排除 Marble Hill 和 Roosevelt Island。

| 文件 | 结构 |
| --- | --- |
| [days.txt](days.txt) | 每天一行，依次为上车日期 YYYYMMDD、周末标识、时长筛选前与筛选后订单量 |
| [loads.txt](loads.txt) | 每天 8 行、每列一个原始区。行顺序为全天订单、全天秒数、早高峰订单、早高峰秒数、晚高峰订单、晚高峰秒数、早高峰实际重叠秒数、晚高峰实际重叠秒数 |
| [flows.txt](flows.txt) | 每天堆叠 3 个 64 × 64 有向矩阵，依次对应全天、早高峰和晚高峰。行为起点，列为终点。求解目标只使用全天矩阵，排除对角项 |
| [adj.txt](adj.txt) · [centers.txt](centers.txt) | 64 × 64 共边矩阵及 64 × 2 投影质心坐标 |
| [named_districts.csv](named_districts.csv) | 旧研究的区名和三张基线地图，由[早期结果](../experiments/study/results/named_districts.csv)提供 |
| [cases.txt](cases.txt) | 小图中心的 TLC 编号、区数、可行分区总数、按 `zones.txt` 顺序的节点索引，末尾以 0 填充 |
| `covers1.txt` 至 `covers12.txt` | 每行是一个不计组号重复的可行分区。子图编号对应 `cases.txt` 的行号 |
| [sources.csv](sources.csv) · [taxi_zones.zip](taxi_zones.zip) | 下载清单及原始地理区划，详见[来源和授权](../NOTICE.md) |

使用 `python -m manhattan prepare` 从校验过的原始订单重建动态矩阵和小图。基线、质心与共边关系可以在[前期实验](../experiments/)中追溯。
