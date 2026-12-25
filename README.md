# 专业综合实践 · 作业二

## 基于 TuGraph 的 CollegeMsg 校园消息网络分析

| 项目 | 信息 |
| --- | --- |
| 姓名 | 王涌琦 |
| 学校 | 中央财经大学 |
| 学院 | 统计与数学学院 |
| 班级 | 数据科学与大数据技术 23 级 |
| 提交文件 | [实验报告 PDF](output/TuGraph-Assignment2.pdf) |

### 数据集（3 分）

CollegeMsg 是斯坦福大学 SNAP 发布的时序网络数据，采集自加州大学欧文分校的在线社交平台。原始文件每行记录发送者 ID、接收者 ID 和 Unix 时间戳。本次校验得到 1,899 位用户、59,835 条消息，合并同方向用户对后得到 20,296 条有向边，涵盖约 193.71 天。该图可用于分析消息流中的网络位置与用户连接模式。[SNAP 官方数据说明](https://snap.stanford.edu/data/CollegeMsg.html) · [原始数据下载](https://snap.stanford.edu/data/CollegeMsg.txt.gz)

### 图数据分析（9 分）

通过 `lgraph_import` 将数据导入 TuGraph 4.5.2 的 `college_msg` 子图。用 `User` 表示用户，以 `MESSAGED` 记录有向消息关系。边属性保留次数及首次、末次时间戳。客户端从数据库完整读回用户 ID、有向边和次数，并与导入表逐行核对。

- **PageRank**。在有向图上运行 TuGraph 原生过程，并与阻尼系数为 0.85 的 Python 实现交叉核对。用户 32 排首位，两者前十完全一致。原生分数归一化后与 Python 结果的 L1 差为 3.56e-08。写回数据库的是 Python 得到的归一化分数。
- **Node2Vec**。从 TuGraph 读取图并投影为无向图，使用有偏随机游走和 Skip-gram 训练。全部 1,899 个用户均生成 32 维向量，并已写回数据库。以用户 32 为例，余弦相似度最高的其他用户 ID 为 1838，相似度约 0.9522。
- 排名、近邻解释、Cypher 查询及运行记录见 PDF 和 `results/`。Node2Vec 由 Python 基于 TuGraph 读出的图计算，结果再写回 TuGraph。完整实验代码随仓库提供。

### 实验复现

环境为 Python 3.13、Docker Desktop 和 TuGraph 4.5.2。分析脚本实测使用 NumPy 2.3.5、SciPy 1.16.3、Gensim 4.4.0。PDF 生成另需 ReportLab 与 Windows 宋体、黑体。启动 Docker 后，在此目录运行：

```powershell
python prepare.py
powershell -ExecutionPolicy Bypass -File deploy.ps1
python analyze.py
python build_report.py
```

按提示输入作业二容器的 TuGraph 口令。脚本也支持通过当前进程的 `TUGRAPH_PASSWORD` 环境变量读取口令。Web 端口为 `http://127.0.0.1:7072`，Bolt 地址为 `bolt://127.0.0.1:7689`。两端口仅绑定本机。若下载需要代理，可在 `prepare.py` 后加 `--proxy`。

- `data/` 提供导入配置和数据校验摘要。`prepare.py` 从 Stanford SNAP 下载原始压缩文件，并生成两张导入表。
- `results/` 保存导入校验、原生及写回后的 Cypher 查询结果、PageRank 全量 CSV 与 Node2Vec 向量。
- `queries.cypher` 可在选中 `college_msg` 子图后逐条运行。
