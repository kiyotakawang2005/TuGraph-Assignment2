"""Build the submission PDF from the verified database and algorithm results."""
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.colors import black
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
source = json.loads((ROOT / "data/source_stats.json").read_text(encoding="utf-8"))
stats = json.loads((ROOT / "results/summary.json").read_text(encoding="utf-8"))
check = json.loads((ROOT / "results/tugraph-analysis-check.json").read_text(encoding="utf-8"))
rank, emb = stats["pagerank"], stats["node2vec"]
pdfmetrics.registerFont(TTFont("CN", "C:/Windows/Fonts/simsun.ttc", subfontIndex=0))
pdfmetrics.registerFont(TTFont("CN-Bold", "C:/Windows/Fonts/simhei.ttf"))
INK = black
W, H = A4
LEFT = 55
COL = W - LEFT * 2
pdf = Canvas(str(OUT / "TuGraph-Assignment2.pdf"), pagesize=A4)
pdf.setTitle("作业二 · CollegeMsg 校园消息网络的 TuGraph 图分析")
pdf.setAuthor("王涌琦")
body = ParagraphStyle("Body", fontName="CN", fontSize=11.5, leading=18, wordWrap="CJK", textColor=INK)
small = ParagraphStyle("Small", parent=body, fontSize=9.5, leading=14)
cell = ParagraphStyle("Cell", parent=body, fontSize=10, leading=14)
th = ParagraphStyle("TH", parent=cell, fontName="CN-Bold")
cursor = 0


def page(number, title):
    global cursor
    pdf.setFillColor(INK)
    pdf.setStrokeColor(INK)
    pdf.setFont("CN", 9)
    if number == 1:
        pdf.drawCentredString(W / 2, H - 60, "专业综合实践  ·  作业二")
        pdf.setFont("CN-Bold", 21)
        pdf.drawCentredString(W / 2, H - 95, title)
        pdf.setFont("CN", 10)
        pdf.drawCentredString(W / 2, H - 121, "中央财经大学统计与数学学院 · 数据科学与大数据技术 23 级 · 王涌琦")
        cursor = H - 151
    else:
        pdf.drawString(LEFT, H - 48, "专业综合实践 · 作业二")
        pdf.setLineWidth(0.4)
        pdf.line(LEFT, H - 55, W - LEFT, H - 55)
        pdf.setFont("CN-Bold", 19)
        pdf.drawString(LEFT, H - 88, title)
        cursor = H - 113
    pdf.setFont("CN", 9)
    pdf.drawCentredString(W / 2, 29, str(number))


def heading(text):
    global cursor
    pdf.setFont("CN-Bold", 13)
    pdf.setFillColor(INK)
    pdf.drawString(LEFT, cursor - 12, text)
    cursor -= 25


def para(text, style=body):
    global cursor
    item = Paragraph(text, style)
    _, height = item.wrap(COL, H)
    item.drawOn(pdf, LEFT, cursor - height)
    cursor -= height + 10


def code(text):
    global cursor
    lines = text.strip().splitlines()
    height = len(lines) * 12 + 17
    pdf.setStrokeColor(INK)
    pdf.setLineWidth(0.45)
    pdf.rect(LEFT, cursor - height, COL, height, fill=0, stroke=1)
    pdf.setFillColor(INK)
    pdf.setFont("Courier", 8.5)
    for i, line in enumerate(lines):
        assert pdfmetrics.stringWidth(line, "Courier", 8.5) <= COL - 20, line
        pdf.drawString(LEFT + 10, cursor - 15 - i * 12, line)
    cursor -= height + 12


def table(rows, columns):
    global cursor
    data = [[Paragraph(escape(str(value)), th if i == 0 else cell) for value in row]
            for i, row in enumerate(rows)]
    block = Table(data, colWidths=columns)
    block.setStyle(TableStyle([
        ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK),
        ("LINEBELOW", (0, 0), (-1, 0), 0.45, INK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LINEBELOW", (0, -1), (-1, -1), 0.8, INK),
    ]))
    _, height = block.wrap(COL, H)
    block.drawOn(pdf, LEFT, cursor - height)
    cursor -= height + 13


def end():
    assert cursor >= 52, (pdf.getPageNumber(), cursor)
    pdf.showPage()


page(1, "CollegeMsg 校园消息网络的图分析")
heading("实验问题")
para("校园社交平台中，哪些用户在消息网络中的位置更重要？在互动网络中，哪些用户具有相近的连接模式？本实验用 TuGraph 管理时序消息数据，用 PageRank 和 Node2Vec 分别考察这两个问题。")
heading("数据来源与字段")
para('CollegeMsg 来自加州大学欧文分校在线社交平台，由 Stanford SNAP 公开发布。每行包含发送方 ID、接收方 ID 和以秒计的 Unix 时间戳。文件保留消息事件信息，适合构建有向时序图。')
para('<link href="https://snap.stanford.edu/data/CollegeMsg.html" color="#000000">SNAP 数据说明</link>　'
     '<link href="https://snap.stanford.edu/data/CollegeMsg.txt.gz" color="#000000">原始数据 CollegeMsg.txt.gz</link>', small)
table([
    ["统计项", "本次实际核验"],
    ["用户", f"{source['nodes']:,} 个唯一 ID"],
    ["消息", f"{source['events']:,} 行，达到公开数据集至少 1 万行的要求"],
    ["有向用户对", f"{source['pairs']:,} 对，无自环"],
    ["观测时段（UTC）", f"{source['first_utc'][:10]} 至 {source['last_utc'][:10]}，约 {source['elapsed_days']:.2f} 天"],
], [130, COL - 130])
heading("评分项与证据")
table([
    ["评分项", "分值", "报告页码"],
    ["数据来源、用途、结构", 3, "第 1 页"],
    ["基于 TuGraph 的图分析与节点嵌入", 9, "第 2-5 页"],
], [248, 48, COL - 296])
end()

page(2, "一、图建模与数据导入")
para("将发送者与接收者的 ID 合并得到用户表。按有序对 (SRC, DST) 汇总消息事件，保留消息总数及首次、末次时间戳。A→B 与 B→A 分别存储。")
table([
    ["标签", "类型与方向", "属性"],
    ["User", "顶点", "id（INT32，主键）"],
    ["MESSAGED", "User → User", "count（INT32），first_ts、last_ts（INT64）"],
], [115, 120, COL - 235])
heading("本机执行")
para("复用 Docker Desktop 中已下载的 TuGraph 4.5.2 镜像。为作业二创建专用容器和数据卷，导入到 college_msg 子图，HTTP 端口绑定到 127.0.0.1:7072。使用下列导入参数。")
code("""lgraph_import -c /workspace/data/import.json -d /var/lib/lgraph/data
  -g college_msg --overwrite false --continue_on_error false""")
heading("在 TuGraph 里核对数据")
code("""MATCH (u:User) RETURN count(u) AS users;
MATCH (:User)-[r:MESSAGED]->(:User)
RETURN count(r) AS edges, sum(r.count) AS messages;""")
para(f"客户端查询确认 {source['nodes']:,} 个用户、{source['pairs']:,} 条有向边，边属性 count 之和为 {source['events']:,}。计算脚本从 TuGraph 读回全部节点 ID 和所有有向边，逐行与导入表比较，全部吻合。")
para("分析链路为 TuGraph 读图 → 原生 PageRank 与 Python 交叉核对 → Python Node2Vec → 两类结果写回 User 顶点 → Cypher 复查排名和向量覆盖率。", small)
end()

page(3, "二、有向消息网络的 PageRank 分析")
para("同一有向用户对的消息频次已保存在 count。本实验的 PageRank 使用无权有向边，让每个用户将权重均分给可达的直接接收者。阻尼系数为 0.85，Python 实现将无出边用户的权重均匀分回全图。")
code("""CALL algo.pagerank(124) YIELD node,pr
RETURN node.id AS id,pr AS score ORDER BY score DESC,id ASC;""")
para(f"Python 验证在第 {rank['iterations']} 轮达到 1e-12 的 L1 收敛阈值，最后一轮差值为 {rank['residual']:.2e}，分数总和为 {rank['sum']:.6f}。调用 TuGraph 原生 PageRank 运行相同迭代步数。两种方法前十重合 {rank['native_top10_overlap']} 位。原生分数总和为 {rank['native_sum']:.6f}，归一化后与 Python 分数的 L1 差为 {rank['native_normalized_l1']:.2e}。下表采用归一化的 Python 结果。")
heading("PageRank 前十（写回 TuGraph 后查询核对）")
table([["排名", "用户 ID", "分数", "入度", "出度"]] +
      [[i, x["id"], f"{x['score']:.9f}", x["in"], x["out"]]
       for i, x in enumerate(rank["top"], 1)], [65, 106, COL - 65 - 106 - 82 - 82, 82, 82])
leader = rank["top"][0]
para(f"用户 {leader['id']} 排名最高，收到来自 {leader['in']} 个不同用户的消息，也向 {leader['out']} 个不同用户发过消息。分数由整个有向网络的连接关系共同决定，反映的是数据观测期间的网络位置。")
end()

page(4, "三、Node2Vec 节点嵌入")
para("从 TuGraph 读取有向边后，训练时把同一用户对的双向连接合并成无向无权边，使两端都可参与随机游走。每次转移根据前一节点分配权重，返回前一节点取 1/p，移向与前一节点相邻的节点取 1，其余取 1/q。q=2 鼓励游走在近邻区域采样。")
code("""weights = [1/p if x == previous else
           1 if x in neighbors[previous] else 1/q for x in options]
model = Word2Vec(walks, vector_size=32, window=5, sg=1,
                 negative=5, sample=0, workers=1, seed=42, epochs=10)""")
para(f"本次投影有 {emb['undirected_pairs']:,} 条无向边。p=1、q=2，每个节点生成 10 条游走，每条最多 25 个节点，共 {emb['walk_count']:,} 条。以 Skip-gram 训练 32 维向量，{emb['nodes']:,} 个用户均有结果。")
heading(f"与用户 {emb['example_id']} 最相似的五位用户")
table([["用户 ID", "余弦相似度", "直接联系", "联系人总数", "共同联系人"]] +
      [[x["id"], f"{x['cosine']:.4f}", "有" if x["direct_contact"] else "无", x["contacts"], x["common_contacts"]]
       for x in emb["similar_users"]], [76, 110, 90, 106, COL - 382])
example = emb["similar_users"][0]
para(f"用户 {example['id']} 的余弦相似度最高（{example['cosine']:.4f}），"
     f"其联系人总数为 {example['contacts']}，与用户 {emb['example_id']} 有直接联系，共同联系人为 {example['common_contacts']}。"
     f"用户 {emb['example_id']} 在投影图上有 {emb['example_contacts']} 个联系人。前五位相似用户的唯一联系人都是该用户，因此随机游走经常把这些节点与同一枢纽放进同一个上下文。"
     "这里的高相似度反映游走中的邻近性。方向、频次和时间顺序仍需回到原图查询。")
end()

page(5, "四、结果核验与复现")
para("在 User 顶点新增 pagerank 和 embedding 字段，分别存储收敛后的 Python PageRank 浮点数及 32 维向量的 JSON 字符串。用原生 PageRank 独立核对，并逐节点检查写入结果。")
heading("查询结果覆盖率")
code("""MATCH (u:User)
WHERE u.embedding IS NOT NULL AND u.embedding <> ''
RETURN count(u) AS embedded;""")
para(f"数据库实际返回 {check['embedding_coverage'][0][0]:,} 个已写入向量的用户。读回用户 {emb['example_id']} 的向量，解析后确认 {check['verified_embedding_dimensions']} 维并与计算结果逐元素核对。TuGraph 排名前十的用户 ID 和分数也通过核对。")
heading(f"用户 {emb['example_id']} 的部分出向关系")
table([["接收方 ID", "消息次数"]] + check["outgoing_neighbors"], [COL / 2, COL / 2])
heading("复现")
code("""python prepare.py
powershell -ExecutionPolicy Bypass -File deploy.ps1
python analyze.py
python build_report.py""")
para("prepare.py 校验并生成导入表，deploy.ps1 启动专用子图，analyze.py 通过本机 REST 执行查询、计算和写回。results 目录保存查询记录、排名 CSV 和节点向量。build_report.py 从实测结果生成此报告。", small)
para("参考资料  Panzarasa、Opsahl 与 Carley（2009），CollegeMsg 原始研究。"
     "Grover 与 Leskovec（2016），node2vec。TuGraph 4.5.2 Cypher 与 OLAP 文档。", small)
end()

pdf.save()
print(OUT / "TuGraph-Assignment2.pdf")
