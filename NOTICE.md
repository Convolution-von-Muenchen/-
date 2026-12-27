# 授权范围和数据来源

[MIT 许可证](LICENSE)适用于本次新增的原创程序代码，即 `solver/`、`manhattan/`、`tests/`、`.github/workflows/`、`demo/template.html` 的程序部分，以及 `extensions/`、`experiments/review/` 和 `experiments/study/` 中新增的 Python、北太天元与演示程序。网页中嵌入的数据与代码分开处理。许可证标准文本见 [Open Source Initiative](https://opensource.org/license/mit)。

[FlowCut](plugins/FlowCut/README.md) 的原创接口、分区评分和搜索代码及 [北太天元调用脚本](extensions/refine_flowcut.m) 同样采用本仓库 MIT 许可。构建时使用 [METIS 5.2.1](https://github.com/KarypisLab/METIS/tree/v5.2.1) 和 [GKlib 804361c](https://github.com/KarypisLab/GKlib/tree/804361cce8dbf2459863d329498dbe0f2d34d68e)。两者按 Apache 2.0 授权，随二进制保留[许可与第三方声明](plugins/FlowCut/licenses/)，包括随机数生成器声明。部分接口参考 [dgleich/metismex](https://github.com/dgleich/metismex) 的调用约定。北太天元及 SDK 由使用者自行安装。

以下材料不纳入这份 MIT 授权。

| 材料 | 来源和使用说明 |
| --- | --- |
| `experiments/taxi/` | 组员原始作品，由[原仓库的压缩包](https://github.com/Convolution-von-Muenchen/-/blob/bc37ff75be84263f796b3a09f1c793a5ff1880bb/taxi.zip)展开。保留原作者权利和[原数据说明](experiments/taxi/sources.txt)，本次整理未为该部分新增许可。 |
| `reports/`、研究图表、论文、结果表、求解记录 | 供核验和引用。请标注项目及提交号，原有作者权利及数据来源条款分别保留。 |
| 出租车及区划 | [纽约市 TLC 数据页](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page)和[黄色出租车数据字典](https://www.nyc.gov/assets/tlc/downloads/pdf/data_dictionary_trip_records_yellow.pdf)。仓库提供汇总矩阵、派生统计以及 [TLC 原始区界包](https://d37ci6vzurychx.cloudfront.net/misc/taxi_zones.zip)。使用者应遵循来源所列条件。TLC 未对本项目提供背书。 |
| 校园数据及其改编 | [SocioPatterns 高中接触与友谊网络](https://sociopatterns.org/datasets/high-school-contact-and-friendship-networks/)，引用 R. Mastrandrea, J. Fournet, A. Barrat (2015), [PLOS ONE 10(9), e0136497](https://doi.org/10.1371/journal.pone.0136497)。对接触、友谊与班级数据做了图构造、聚合及统计绘图，相关改编部分遵循 [CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/)，保留署名、非商业和相同方式共享条件。 |
| 机构邮件与维基投票 | Stanford SNAP 的 [email-Eu-core](https://snap.stanford.edu/data/email-Eu-core.html) 和 [Wiki-RfA](https://snap.stanford.edu/data/wiki-RfA.html)。请按各来源要求引用原研究。仅分发汇总统计和重建程序。 |
| 共享单车 | [Citi Bike System Data](https://citibikenyc.com/system-data) 的 JC 月文件，见[数据使用条款](https://citibikenyc.com/data-sharing-policy)。仅发布独立研究的汇总结果、分析程序与来源链接。逐笔行程和站点级流量表由复现者从原始来源在本地生成。项目与运营方无隶属或背书关系。 |

## 数据清单

- 扩展研究的[2024—2025 清单](extensions/data/sources.csv)和[2026 年 1—10 月清单](extensions/data/followup.csv)共含 68 个出租车和单车月文件。补充的校园接触预测仅展示聚合评价和数值误差，数据改编沿用上列 SocioPatterns 署名与许可。

- [主研究的 9 份行程清单](data/sources.csv)及[早期实验的来源清单](experiments/study/data/sources.csv)记录文件名、下载地址和 SHA-256。下载程序在处理前检查每个文件，发现上游版本变化即停止。
- [区界包](data/taxi_zones.zip)的 SHA-256 为 `f6d711917bb4340f8f644d5366c51665489eb2d426dd1a4a55677721ae5adf17`。地图按 TLC 分区编号关联，简化几何仅用于交互显示。
- 不发布逐笔行程、社交关系矩阵、个人分组、维基投票原文或用户标识。社交分析只讨论群体结构，不推断个人身份或立场。

## 学术说明

原始研究问题与算法比较由组员提出。新增工作使用了 AI 辅助设计、编程、数值核验、图表和报告起草。期末报告公开版仅按工作内容介绍项目分工，软件和 AI 工具的使用见附录 C。展示视频由小组成员制作，保留原作者权利。成员姓名、学号及实名分工表仅用于本地课程提交。正式引用请使用 [CITATION.cff](CITATION.cff) 和提交号，并另行注明实际采用的原始数据来源。
