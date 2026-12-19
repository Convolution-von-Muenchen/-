# 研究沿革与扩展实验

[最初的项目说明](https://github.com/Convolution-von-Muenchen/-/blob/bc37ff75be84263f796b3a09f1c793a5ff1880bb/README.md)提出了两个方向。交通网络希望减少跨区行程并保持地理连通，社交网络希望从互动关系中恢复已知群体。两者使用不同的验证指标。本目录保留研究过程，主研究结论以[当前报告](../reports/research.pdf)为准。

## 01　原始固定四分区

[taxi/](taxi/) 展开组员原压缩包，省略编辑器备份。保留原始代码、说明、输入和结果。原压缩包仍可从[原始提交](https://github.com/Convolution-von-Muenchen/-/blob/bc37ff75be84263f796b3a09f1c793a5ff1880bb/taxi.zip)取得。这个目录不适用新增代码的 MIT 许可。

在 2019 年 7 月全市 240 区和曼哈顿 66 区上，对比贪心、五选一、扰动贪心、退火、抽样 KL 和束搜索。前 21 天训练、后 10 天验证。进入 `experiments/taxi` 运行以下命令，从边表和已发布标签独立复核。

```sh
python audit.py city
python audit.py manhattan
```

详见[原始说明](taxi/README.md)和[汇总表](taxi/summary.csv)。原作者的环境说明只针对本阶段。

## 02　全市地理连通性

[review/](review/) 比较 20 个随机种子下不同地理惩罚。软惩罚可以改善紧凑程度，却无法保证每组相连。这个结果促使后续研究把连通性改为硬约束。进入 `experiments/review` 后依次运行 `python check_geography.py` 和 `python plot_geography.py`。

![全市 240 区地理对照](review/geography.png)

## 03　第一版连通分区和社交网络

[早期报告](study/output/pdf/study.pdf) · [早期地图](study/output/Manhattan.html) · [交通方案表](study/results/traffic.csv) · [社交方案表](study/results/social_summary.csv) · [维基投票对照](study/results/vote_stress.csv)

早期研究覆盖 2019 年 7 月至 2020 年 2 月。R4 优先降低跨区比例，R12 兼顾全天均衡，R17 加入早晚高峰。旧报告未按载客时长重新筛选，直接比较两版的绝对数值会混入样本差异。现版按同一批有效订单重新评价这三张地图。

社交实验按接触、友谊、邮件、共同参与和投票方向分别构图。校园前三天二值接触图在 327 名活跃参与者上恢复了 9 个班级，谱聚类 ARI 为 1.00。自报友谊只覆盖 134 人，ARI 为 0.41。两个样本的覆盖范围不同，不能只用这两个数比较边的价值。邮件与投票结果也不能用来给个人贴标签。

以下操作均在 `experiments/study` 执行。只复核早期交通结果用 `python verify.py`。要从头运行所有实验，先按[来源和授权](../NOTICE.md)确认研究用途，然后执行以下步骤。

1. 运行 `python prepare.py social` 获取并核验校园、邮件、投票来源，在本地构造社交矩阵。若也要重建早期出租车输入，可另运行 `python prepare.py taxi`。两者可用 `--raw` 指定已有数据目录，默认共用仓库根目录的 `raw/`。
2. 北太天元中调用 `run_study()` 重算两条路线。只做社交部分可调用 `social_study()`。社交输入与个人级结果都由 Git 忽略。
3. 依次运行以下命令，重算统计表和演示，再核对局部最优性和外部标签。

```sh
python evaluate_traffic.py
python evaluate_social.py
python check_votes.py
python figures.py
python demo.py
python verify.py --social
```

校园研究使用 [SocioPatterns](https://sociopatterns.org/datasets/high-school-contact-and-friendship-networks/)，引用 [Mastrandrea、Fournet 与 Barrat，2015](https://doi.org/10.1371/journal.pone.0136497)。相关改编按 [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/) 共享。请勿将个人级矩阵、投票文本或身份信息提交到仓库。
