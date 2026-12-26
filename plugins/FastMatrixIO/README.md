# FastMatrixIO 0.1.0

北太天元 2026 的 BEX 插件。将无表头、等列数的实数文本矩阵读为二维 double，保持文件中的行列顺序。单独读取矩阵无需 FlowCut 或 MATLAB。测试环境为 Windows x64、北太天元 2026 Update 1 社区版、BEX ABI 2。

## 安装与调用

使用安装包时，将 plugins/FastMatrixIO 整个目录放到北太天元安装目录下的 plugins 目录中。保留 main.dll 和 config.json。加载后可直接调用 fastreadmatrix。

~~~matlab
rc=load_plugin('FastMatrixIO');
assert(rc==0 || rc==100);
A=fastreadmatrix('data/adj.txt');
Z=fastreadmatrix('tmp/seeds.txt',64);
F=fastreadmatrix('tmp/flows.txt',2016,1);
~~~

- 第一个参数可为相对当前北太工作目录的路径或绝对路径。路径支持字符行向量和字符串标量。
- 第二个参数是期望列数。省略或填 0 时由首个非空行确定。行宽不符会报错，避免将错位的数据重新拼接成矩阵。
- 第三个参数控制解析线程数，可取 1 至 16。默认按硬件并发数取最多 4 个线程，小于 256 KiB 的文件使用单线程。
- 支持空格、制表符分隔的数值文本或简单逗号分隔文件。支持 LF、CRLF、UTF-8 BOM、空白行、正负号、小数和科学计数法。小数点为句点。拒绝表头、带引号字段、缺失值、注释、NaN、Inf 和超出 double 可表示范围的数。空文件返回空矩阵。超出 double 精确整数范围的数值可能发生舍入。
- 只面向普通的数值文本。文件整块载入内存，文件长度上限为 2 GiB 减 1 字节。除原始文本还需要输出矩阵和行索引的内存，实际可读大小受本机内存限制。无磁盘缓存，也不会跨次保留文件内容。

## 设计

一次读入原文件，扫描行起点，按行分配线程。常见的短整数直接累积，其他数值用 C++17 from_chars 解析，避开逐项格式化输入。各线程在局部缓冲区解析一小块行，再按列写入输出矩阵的互不重叠区域。主线程负责调用 BEX 接口，等待所有线程完成后再交付矩阵或抛出错误。

## 曼哈顿出租车示例

在出租车仓库根目录按原项目说明运行 python -m extensions.seeds，生成 2025 年训练矩阵。在北太天元中以同一仓库为工作目录，安装 FlowCut 0.3.1 及本插件，执行以下代码。若单独下载示例，请把 addpath 的目录改为本机 examples 目录。

~~~matlab
r=load_plugin('FastMatrixIO'); assert(r==0 || r==100);
r=load_plugin('FlowCut'); assert(r==0 || r==100);
addpath('plugins/FastMatrixIO/examples');
[trace,audit]=refine_fastio();
~~~

示例只替换数据读取并使用独立输出路径 tmp/fastio_trace.txt 和 tmp/fastio_neighborhood.txt。原始 refine.m 与 refine_flowcut.m 保持可用，原始输入和这两个程序的输出不会被覆盖。

## 构建和复测

从仓库根目录使用 Python 3 和 MinGW-w64 POSIX 线程版构建，本次为 GCC 13.2。脚本只写插件源码目录，构建后请按上方步骤安装。

~~~powershell
python plugins/FastMatrixIO/build.py --baltam D:\baltamatica
~~~

在具备 FlowCut 0.3.1 与 FastMatrixIO 源码及编译产物、并已生成训练输入的仓库中执行以下命令。请用新的独立目录，以免覆盖旧计时。prepare.py 会读取仓库脚本，自动在副本中加入计时语句，保留原有求解步骤。fixtures.py 生成格式与报错测试所用的独立文件。

~~~powershell
python plugins/FastMatrixIO/tests/prepare.py . tmp/fastio-run
python plugins/FastMatrixIO/tests/fixtures.py tmp/fastio-run
~~~

在北太天元加载这两个插件，切到 tmp/fastio-run 并执行 test_fastmatrixio() 和 benchmark_fastio()。通过标志为 FASTIO_TESTS_OK 及 FASTIO_BENCHMARK_OK。最后从仓库根目录执行以下命令，可单独复算已归档的 CSV。

~~~powershell
python plugins/FastMatrixIO/tests/analyze.py tmp/fastio-run/times.csv
~~~

计时详情见 [实验记录](benchmarks/README.md)。插件以项目 MIT 许可发布。
