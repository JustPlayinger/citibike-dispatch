# 纽约共享单车早高峰调度与回测

用 2025 年第三季度的纽约 Citi Bike 行程，回答早高峰前最多搬运 100 辆车、站距不超过 1 千米时，哪些站应当补车、从哪里调车，以及调出站会付出什么代价。

**接手请先读 [项目交接文档](HANDOFF.md)**。可直接查看 [实验报告 PDF](docs/report.pdf)、[可编辑 Word](docs/report.docx)、[本地复现步骤](运行说明.md) 和 [集群复现步骤](集群运行说明.md)。

## 从新电脑开始

获得私有仓库读取权限后，执行以下命令。也可以下载仓库 ZIP 并解压。

```sh
git clone https://github.com/JustPlayinger/citibike-dispatch.git
cd citibike-dispatch
python scripts/audit_report.py
python -m unittest discover -s tests -v
```

验证使用 Python 3.10 及以上版本的标准库。在本地浏览器打开 [results/index.html](results/index.html) 即可演示，无需 Python、联网或集群账号。GitHub 上点击 HTML 会显示源码，请在克隆后的文件夹内打开。

## 已验证的结果

- 15,344,656 条有效行程转成站点小时记录，MapReduce 与 DuckDB 的小时计数、预测逐键核验均为零差异。
- 固定 2,224 个站点回测 22 天。四周均值方案有 21 天缓解压力，累计减少 1,338 辆。压力是基于已发生借还的代理指标，不能推算挽回订单。
- 同一个 Spark 程序在 1、2、4 个物理节点的耗时中位数分别为 72.03、38.07、20.47 秒。四节点加速 3.52 倍，详见 [12 轮原始计时表](results/cluster/trials.csv)。

![三种节点规模的 Spark 耗时](results/cluster/speedup.svg)

仓库中的报告已移除个人署名。原始行程、账号、凭据和未脱敏日志不随仓库分发。数据源见 [Citi Bike](https://citibikenyc.com/system-data) 与 [逐文件清单](results/manifest.json)。
