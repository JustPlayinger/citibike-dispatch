# 共享单车早高峰调度项目交接

交接基线为 2026 年 12 月 18 日的 [v1.0.0](https://github.com/JustPlayinger/citibike-dispatch/tree/v1.0.0)。课程大实验满分 10 分，系统难度与创新占 7 分，报告占 2 分，实际多机加速和分析占 1 分。截止时间按课程通知为第 17 周周日。

## 1. 接手人先完成这四件事

- [ ] 使用自己的 GitHub 账号访问[私有仓库](https://github.com/JustPlayinger/citibike-dispatch)，克隆后进入项目根目录。若显示 404，请仓库所有者检查邀请与访问权限。
- [ ] 在本机打开 [results/index.html](results/index.html)，按下节演示一遍。离线页面内嵌聚合数据，复制单个 HTML 到演示电脑也可使用。
- [ ] 运行下方两条命令。第一条末行应以 `PASS` 开头，第二条应显示 5 项测试和 `OK`。这一步核验已保存的结果，不会下载数据或申请计算节点。
- [ ] 读完[交接版报告](docs/report.pdf)第 4、5、7 页。提交前由原负责人核对署名版 PDF、Word 和提交包，并确认助教现场验收时间。仓库没有记录已提交或已评分。

```sh
python scripts/audit_report.py
python -m unittest discover -s tests -v
```

使用 Python 3.10 或更新版本，Linux 可将命令换成 python3。不要加 -O 参数，核验程序用断言检查数据。仅演示和核验都不需要集群权限。如果需要重测，请单独向助教申请自己的账号。

## 2. 现场演示顺序（约三分钟）

| 操作 | 应看到的结果 | 讲解要点 |
| --- | --- | --- |
| 调度工作台选 9 月 17 日、四周均值、100 辆 | 第一条从 W 41 St & 8 Ave 到 W 43 St & 10 Ave，563.8 米，5 辆 | 只用之前四个周三做预测，距离按球面计算 |
| 点“查看当天实际” | 压力从 9,179 降至 9,087 | 调入站减少 100，调出站增加 8，净改善 92 |
| 历史回测切到 9 月 1 日，再把上限改到 50 辆 | 100 辆时增加 27，50 辆时只增加 2 | 节假日需求偏低，调出站损失大于接收站收益 |
| 计算验证与集群性能 | 对账零差异，四节点中位耗时 20.47 秒 | 指出作业 479 的四个主机任务数，说明同程序单节点基线 |

如果现场网络中断，直接使用本地 HTML。若需要现场运行代码，优先运行上面的核算脚本。若要演示 MapReduce，从[运行说明](运行说明.md)准备好 JDK 和依赖，再跑 8 条边界数据。

## 3. 要改什么，先看哪个文件

| 工作 | 改动入口 | 检查点 |
| --- | --- | --- |
| 清洗、按站点小时计数和滚动预测 | [BikeJobs.java](src/BikeJobs.java)、[BikeSpark.java](src/BikeSpark.java)、[reference.py](scripts/reference.py) | 本地 Java、集群 Java 与独立 SQL 三套实现应遵循相同口径 |
| 站点别名、空间搜索、调度和评分 | [dispatch.py](scripts/dispatch.py)、[测试](tests/test_dispatch.py) | 检查距离、预算、车辆守恒、跨网格邻居和日期泄漏 |
| 预算敏感性和网页 | [figures.py](scripts/figures.py)、[网页模板](src/dashboard.html)、[dashboard.py](scripts/dashboard.py) | 页面是生成文件。改模板后重新打包并复查两天的数值 |
| 性能实验 | [分发脚本](scripts/stage_slurm.sh)、[运行脚本](scripts/slurm_spark.sh)、[日志分析](scripts/analyze_slurm.py) | 检查节点、相同 JAR、输入摘要、每轮任务数和 FINISH |
| 报告 | [Word 交接版](docs/report.docx)、[图表脚本](scripts/report/charts.py)、[正文脚本](scripts/report/compose.py) | 文字与表格含本次实测常量。新数据需要逐项更新 |

数据流从 17 个 CSV 开始，按行程去重后生成借出、归还两个事件，再按站点、日期、小时聚合。MapReduce 的预测结果保存在 [forecast_mr.csv](results/forecast_mr.csv)，DuckDB 的独立预测保存在 [forecast.csv](results/forecast.csv)。[aliases.csv](results/aliases.csv) 将 2,296 个原始编号归并为 2,224 个站点。用文本方式读取编号，避免丢掉末尾零。

## 4. 选择复现范围

**只改网页或业务逻辑。** 先从交接基线开开发分支。只改界面就执行 dashboard.py。修改调度算法则按下列顺序从已有预测表生成结果，最后检查变动。

```sh
git switch -c feature/dispatch-update
python scripts/dispatch.py
python scripts/figures.py
python scripts/dashboard.py
python -m unittest discover -s tests -v
git diff --stat
```

dispatch.py 会重测空间耗时，即使逻辑不变，spatial.json 和内嵌网页也可能变化。audit_report.py 的固定期望值用于验证 v1.0.0。新算法产生不同结果时，保留原版对照，先说明差异再建立新基准。

**全量重算。** 按[本地说明](运行说明.md)重新下载约 3 GB 的 CSV，准备约 15 GB 工作空间。按 [manifest.json](results/manifest.json) 核对输入。先建立 DuckDB 参考结果，再运行 Hadoop 三阶段作业。验收值是 3,365,727 行小时表和 50,512 行原始编号预测，两张表差异都为零。全量脚本会更新 results，建议另用一个克隆目录。

**集群重测。** 参照[集群说明](集群运行说明.md)。登录节点和计算节点目录不共享，需重新分发输入。先核对申请权限、分区、可用主机、网卡和 Spark 路径。不要沿用别人的家目录、凭据或预设节点分配。一个节点运行一个执行器，每个执行器 4 核和 5 GiB 堆。每组预热一次、正式三次，报告使用后三次的中位数。

**重建报告。** 直接编辑 Word 交接版即可改文字。如需从代码生成，在 Windows 安装微软雅黑、Microsoft Word 和 Python，运行以下命令。示例使用 PowerShell 7，输出位于 build/report，确认页码、图表和摘要后再更新 docs。生成脚本不会读取手工改过的 Word。

```powershell
python -m pip install python-docx==1.2.0 Pillow==12.3.0
./scripts/report/export.ps1
```

## 5. 交接时最容易弄错的三处

1. **如何证明真实加速。** 参照 [trials.csv](results/cluster/trials.csv) 与 [资源分配记录](results/cluster/allocation.txt)。作业 477、478、479 对应 1、2、4 台主机。479 第 2 轮任务数为 63、79、74、69，合计 285。计时从输入就绪后读 CSV 到写出摘要，不含排队和分发。不要用本地 Hadoop 的 227.764 秒除以 Spark 的耗时。
2. **为什么整体只下降 0.80%。** 22 天累计最多调 2,200 辆，相对于 166,625 的基线，理论上限为 1.32%。实际调入站减少 1,795、调出站增加 457，净改善 1,338。没有实时库存、空桩和未满足订单记录，不能声称挽回了 1,338 个订单。
3. **哪些结论可以复用。** 目前实测到四节点，默认 HDFS 和 YARN 入口当时不可用，实际采用 Slurm 与 Spark Standalone。试跑 472 未完整结束，排除在统计之外。没有十节点结果，也没有真实道路运输成本或可行性验证。

## 6. 后续优先级和交付边界

当前版本的计算、回测、网页、集群对照与报告均已完成。优先保证现场展示和署名版提交件一致。若继续研究，先扩大节假日样本，按新日期检验保守预算策略，再考虑库存约束和道路距离。不要在当前 22 天上调参后仍把它当全新测试集。

仓库保留源代码、汇总数据、脱敏日志、用于验证的程序包及无个人署名报告。正式署名版由原负责人在本地保存。不要提交个人密钥、口令、登录地址、原始日志、整批行程数据或带学号的报告。
