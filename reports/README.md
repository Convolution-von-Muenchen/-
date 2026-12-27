# 时变需求下曼哈顿出租车运营分区的连通划分与负载均衡

[期末报告 PDF](research.pdf) · [排版源文件](study.tex) · [两区对调演示](../extensions/exchange.html) · [完整数据处理步骤](../docs/reproduce.md)

正文六页，含双插件实验。附录 A 对比分时表现和补充实验，并列出参考文献。附录 B 说明输入、环境和运行顺序。附录 C 介绍分工及软件与 AI 工具的使用。报告聚焦出租车分区。[完整扩展研究](../extensions/README.md)另含单车库存、校园网络和更多敏感性分析。

[观看演示视频](../presentation/README.md) · [独立复现记录](../docs/verification.md)

## 阅读与核验

从仓库根目录运行。安装 Python 3.12 及依赖后，以下核验可离线完成。

```sh
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m manhattan verify
python -m extensions.verify
python -m manhattan.paper --check
```

| 论文内容 | 对应原始结果 |
| --- | --- |
| 表 1 和 2025 年 11 月 30 日示例 | [早期日历](../results/sample.csv)、[2024—2025 年聚合输入](../extensions/data/taxi.npz)、[2026 年聚合输入](../extensions/data/taxi_2026.npz) |
| 表 2 | [36 次小图对照](../results/exact.csv) |
| 图 1、图 2 与表 3 | [分组](../extensions/results/assignments.csv)、[对调分解](../extensions/results/exchange.csv) |
| 表 4 | [北太天元迭代轨迹](../extensions/data/baltamatica_trace.txt)、[分距离计数](../extensions/data/baltamatica_neighborhood.txt) |
| 图 3、表 5 和表 7 | [逐月回放](../extensions/results/taxi_2026.csv)、[窗口统计](../extensions/results/peaks.csv) |
| 表 6 | [双插件配对计时](../plugins/FastMatrixIO/benchmarks/times.csv)、[计时脚本](../plugins/FastMatrixIO/tests/analyze.py)、[章节源码](plugins/FastMatrixIO-section.tex) |
| 附录 A 补充检验 | [搜索半径对比](../extensions/results/radius.csv)、[轨迹](../extensions/results/radius_trace.csv) |

## 用北太天元重新求解

在工作副本中以项目根目录作为当前目录。第一步会写入求解快照，建议保留初始副本供比较。

1. 北太天元 2025 社区版执行 `addpath('solver'); partition_manhattan('all');`，等待 `SOLVE_OK`。
2. 终端运行 `python -m extensions.seeds`，导出训练矩阵。2025 年起点仍由北太天元按月评分选择。
3. 北太天元执行 `addpath('extensions'); refine();`，等待 `REFINE_OK`。
4. 终端运行 `python -m extensions.followup --check-baltamatica`，核对新生成的训练结果及 2026 年回放。分距离记录的五列为轮次、改动区数、可行方案总数、可改进方案数、该距离内的最低得分。
5. 重跑上面的离线核验。附录 A 事后检验也可用 `python -m extensions.radius` 单独执行。完整扩展数据重建见[说明](../extensions/REPRODUCE.md)。

## 重新排版

[制表和绘图程序](../manhattan/paper.py)生成表 1–5、表 7 和三幅图。表 6 的数据来自双插件配对计时，详见[计时实验](../plugins/FastMatrixIO/benchmarks/README.md)。使用仓库内的 [tables.tex](tables.tex) 和现成插图时可以跳过第一条命令。排版环境为 Windows、带 ctex 的 TeX Live 2026、宋体、微软雅黑、Arial 与 Times New Roman。两次编译用来解析交叉引用。

```sh
python -m manhattan.paper
cd reports
xelatex -halt-on-error -interaction=nonstopmode -jobname=research study.tex
xelatex -halt-on-error -interaction=nonstopmode -jobname=research study.tex
```

## 仅在本地补署名

公开版按工作内容说明小组分工，不列个人信息。进入 `reports/`，将 [members.example.tex](members.example.tex) 复制为 `members.tex`，模板已设为五人，依次在 A 至 E 的空花括号中填写姓名、学号与具体分工。人数变化时同步调整 `teamcount`。为防止覆盖已有资料，只在首次填写前复制。首页和附录共享这份信息。

```sh
xelatex -halt-on-error -interaction=nonstopmode signed.tex
xelatex -halt-on-error -interaction=nonstopmode signed.tex
```

本地输出为 `signed.pdf`。提交前核对签名、分工和分页。若分工过长，表格可自动折行。直接编译 `study.tex` 始终生成匿名版。`members.tex`、`signed.pdf` 和编译中间文件均由 Git 忽略。
