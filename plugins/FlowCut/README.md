# FlowCut 0.3.1 · 北太天元分区插件

本插件为[曼哈顿年度固定分区](../../extensions/README.md)提供一个可选的计算入口。它从同一份候选库出发，逐轮检查只改一个区或两个区的方案，保留原来的权重、停止条件和地理连通约束。原版 [refine.m](../../extensions/refine.m) 仍可独立运行。

验证环境为 Windows x64、北太天元 2026 Update 1 社区版、BEX SDK 4.0（ABI 2）。原项目使用北太天元 2025 的流程保持不变。未在 2025 上验证本版插件。

## 安装

如果拿到 Windows 安装包，把解压出的 `plugins/FlowCut` 目录整体放入北太天元安装目录的 `plugins` 下，保留 `config.json`、`main.dll`、`scripts/` 和许可文件。已有同名插件时先卸载并备份旧目录。插件自行链接 METIS，不依赖另一个同名函数库或 MATLAB。

从仓库源码构建时，在根目录运行下面的 PowerShell 命令，把路径改成本机北太天元安装目录。需要 Python 3.12 和 MinGW-w64 的 gcc、g++、ar，本次使用 GCC 13.2 的 POSIX 线程版本。

```powershell
python plugins/FlowCut/build.py --baltam "D:\baltamatica" --download
```

脚本仅在缺少依赖时下载指定版本，核对 SHA-256 后编译，生成 `plugins/FlowCut/main.dll`。离线构建可将 [METIS 5.2.1](https://codeload.github.com/KarypisLab/METIS/zip/refs/tags/v5.2.1) 和 [GKlib 804361c](https://codeload.github.com/KarypisLab/GKlib/zip/804361cce8dbf2459863d329498dbe0f2d34d68e) 分别保存为 `plugins/FlowCut/build/METIS-v5.2.1.zip` 和 `plugins/FlowCut/build/GKlib-804361c.zip`，去掉 `--download`。构建脚本不会向安装目录写文件。手动安装时只需上述运行文件及 [licenses/](licenses/)，分发时同时附上仓库 [MIT 许可](../../LICENSE)。

## 复算论文表 4

1. 按[项目说明](../../reports/README.md)安装 Python 依赖。使用仓库自带的聚合数据和求解快照，在仓库根目录执行 `python -m extensions.seeds`。该命令把 2025 年训练矩阵写入 `tmp/`。
2. 将北太天元的当前目录设为仓库根目录，加载插件并运行测试。下列代码最后一步会计算四轮轨迹并与论文归档逐项比较。

```matlab
rc=load_plugin('FlowCut');
assert(rc==0 || rc==100);
addpath('extensions');
addpath('plugins/FlowCut/tests');
test_flowcut;
test_metis;
test_geography;
test_manhattan;
```

在上述版本中，返回 100 表示插件已加载。出现 `FLOWCUT_MANHATTAN_OK` 表示每轮的 64 个组号、候选数及分距离计数一致，得分差小于 1e−11。四轮分别有 525、496、458、438 个可行邻居。首轮 32 种单区改动均无法改进，493 种双区改动中只有一种可以改进。最终训练得分约为 0.728229035。

3. 日常运行可直接调用 `[trace,audit]=refine_flowcut();`。默认写入 `tmp/flowcut_trace.txt` 和 `tmp/flowcut_neighborhood.txt`，保留原版输出。若要接入现有的独立核验命令，执行 `refine_flowcut(true);`，它会覆盖临时的 `tmp/bt_trace.txt` 和 `tmp/bt_neighborhood.txt`。随后在终端运行 `python -m extensions.followup --check-baltamatica`。该命令会按原仓库流程重算扩展结果，建议在独立工作副本中运行。

## 实现与计时

- [refine_flowcut.m](../../extensions/refine_flowcut.m) 沿用原始训练数据与目标函数。地理邻接图负责连通性，按天聚合的区际客流和三个时间窗口的载客时长用于评分。
- `flowcut_catalog` 对 64 区地图按组内成员集合缓存组内流量和时长。2025 年有 21,433 张起始地图，85,732 个分组对应 10,614 种不同集合。缓存只在本次调用有效。
- `flowcut_neighbors` 检查最终地图的地理连通、每组 5–36 区及训练上车量 15%–35% 的限制。最小组规模大于本轮修改数时，每个组都会保留旧成员，因此可提前排除无法与旧成员连接的新增节点。最后仍检查实际连通性。
- `flowcut_local` 只更新涉及改动节点的边和负载，同时修正两端都发生移动的边。通用接口支持半径 1–4，本项目固定为 2。搜索结果只保证在当前邻域内没有更好的可行改动。
- `flowcut_metis`、`metispart`、`metisdice` 另提供通用图划分接口，后两者支持 [metismex](https://github.com/dgleich/metismex) 的部分无绘图用法。论文复算保留原候选库，未用 METIS 重新选择起点。通用交换优化接口见 [scripts/](scripts/)。

完成训练数据准备、加载插件及添加测试目录后，调用 `times=benchmark_manhattan();` 即可对比两种入口。此命令会重写两套临时输出，并将四对原始秒数写入 `tmp/flowcut_timing.csv`。测试包含读取、归一化、选起点、搜索和写表，不含启动、训练数据导出、独立核对。方法与测试记录见[计时说明](benchmarks/README.md)。
