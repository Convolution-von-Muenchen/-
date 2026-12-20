# 贡献指南

问题可在 [Issues](https://github.com/Convolution-von-Muenchen/-/issues) 中报告。请提供提交号、运行环境、最短复现步骤和目标表格的行名，隐去账户信息和本机路径。

## 本地检查

在 Python 3.12 环境中安装 [requirements.txt](requirements.txt)，然后在项目根目录运行以下命令。

```sh
python -m pip install ruff==0.17.8
ruff check manhattan extensions tests
ruff format --check manhattan extensions tests
python -m unittest discover -s tests -v
python -m manhattan verify
python -m extensions.verify
```

若调整求解程序，依照[复现指南](docs/reproduce.md)在北太天元复算对应任务。请在合并请求里记录训练及验证时间窗、候选预算、约束、所用基线、变化前后数值和运行时间。改变目标函数时，也要同步修改独立验证与小图对照。

扩展研究的[复现说明](extensions/REPRODUCE.md)区分离线检查与从公开源重建的范围。

## 结果变更

- 将算法变动与大规模结果更新分成不同提交，便于审阅。
- 选图后再查看压力测试。若用已查看的数据调参，请把它标为回放并单列新的外推检验。
- 保留可定位到代码版本的来源清单。不要上传原始订单、个人关系、投票明细、用户标识、访问凭据或课程通知。
- 新增原创代码沿用 [MIT](LICENSE)。若包含他人作品或新数据源，请在 [NOTICE.md](NOTICE.md) 说明出处和适用条件。
