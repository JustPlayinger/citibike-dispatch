from pathlib import Path
from docx import Document
from docx.shared import Pt,Cm,RGBColor
from docx.oxml import OxmlElement as el
from docx.oxml.ns import qn
from docx.enum.text import WD_ALIGN_PARAGRAPH as A, WD_TAB_ALIGNMENT
from docx.enum.table import WD_TABLE_ALIGNMENT,WD_CELL_VERTICAL_ALIGNMENT
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.text.run import Run
out=Path('build/report')
out.mkdir(parents=True,exist_ok=True)
doc=Document()
sec=doc.sections[0]
sec.page_width=Cm(21);sec.page_height=Cm(29.7);sec.left_margin=sec.right_margin=Cm(2.4)
sec.top_margin=Cm(2.38);sec.bottom_margin=Cm(2.22);sec.header_distance=Cm(1.22);sec.footer_distance=Cm(1.1)
W=16.2
ink='172A39';blue='163F5B';teal='006961';grey='465D6A'
def x(tag,**args):
 e=el('w:'+tag)
 for k,v in args.items():e.set(qn('w:'+k),str(v))
 return e
def font(r,size=12,c=ink,b=False,cn='宋体',en='Times New Roman'):
 r.font.name=en;r.font.size=Pt(size);r.font.bold=b;r.font.color.rgb=RGBColor.from_string(c)
 rf=r._element.get_or_add_rPr().rFonts
 rf.set(qn('w:eastAsia'),cn)
 return r
def txt(p,t,size=12,c=ink,b=False,cn=None,en='Times New Roman'):
 return font(p.add_run(t),size,c,b,cn or ('微软雅黑' if b else '宋体'),en)
def fmt(p,height=19.5,before=0,after=5,align=A.JUSTIFY):
 pf=p.paragraph_format;pf.space_before=Pt(before);pf.space_after=Pt(after);pf.line_spacing=Pt(height);p.alignment=align
 pf.widow_control=True
 pf.element.get_or_add_pPr().append(x('snapToGrid',val=0))
 return p
for sty,sz in [('Normal',12),('Title',18),('Heading 1',15),('Heading 2',12.5),('Caption',10.5)]:
 s=doc.styles[sty];font(s,sz,ink,sty not in ['Normal','Caption'],'宋体' if sty=='Normal' else '微软雅黑')
 s.font.italic=False
 for prop in ['asciiTheme','hAnsiTheme','eastAsiaTheme']:
  s._element.rPr.rFonts.attrib.pop(qn('w:'+prop),None)
 for k in ['pBdr']:
  for n in s._element.get_or_add_pPr().findall(qn('w:'+k)):s._element.pPr.remove(n)
def link(p,t,url,sz=11):
 h=el('w:hyperlink');h.set(qn('r:id'),p.part.relate_to(url,RT.HYPERLINK,is_external=True))
 r=txt(p,t,sz,teal,False,'微软雅黑');r.underline=True;h.append(r._r);p._p.append(h)
def para(t,lead='',height=19.5,after=5):
 p=fmt(doc.add_paragraph(),height,after=after)
 if lead:txt(p,lead,12,ink,True)
 else:p.paragraph_format.first_line_indent=Pt(24)
 txt(p,t);return p
def h(t,new=True):
 p=fmt(doc.add_paragraph(style='Heading 1'),26,0 if new else 6,8,A.LEFT);txt(p,t,15,blue,True)
 if new:p.paragraph_format.page_break_before=True
def sub(t):
 p=fmt(doc.add_paragraph(style='Heading 2'),22,6,4,A.LEFT);txt(p,t,12.5,teal,True)
def note(t):
 p=fmt(doc.add_paragraph(),16,4,5,A.LEFT);txt(p,t,10.5,grey)
def eq(t):
 p=fmt(doc.add_paragraph(),21,1,5,A.CENTER);txt(p,t,12.5,blue,False,'宋体','Cambria')
def caption(t,above=True):
 p=fmt(doc.add_paragraph(style='Caption'),17,5 if above else 2,4 if above else 6,A.CENTER)
 p.paragraph_format.keep_with_next=above;txt(p,t,10.5,grey,False,'微软雅黑')
def fig(n,t,w=W):
 p=fmt(doc.add_paragraph(),15,5,0,A.CENTER);p.paragraph_format.line_spacing=1.0;p.paragraph_format.keep_with_next=True
 a=p.add_run().add_picture(str(out/(n+'.png')),width=Cm(w));a._inline.docPr.set('descr',t)
 caption(t,False)
def table(rows,widths,nums=(),sz=11,pad=62):
 t=doc.add_table(rows=0,cols=len(widths));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
 widths=[w*W/sum(widths) for w in widths]
 for col,w in zip(t.columns,widths):col.width=Cm(w)
 pr=t._tbl.tblPr
 margins=x('tblCellMar')
 for k,v in [('top',pad),('bottom',pad),('left',80),('right',80)]:margins.append(x(k,w=v,type='dxa'))
 pr.append(margins)
 borders=x('tblBorders')
 for side in ['top','bottom','insideH']:
  borders.append(x(side,val='single',sz=7 if side!='insideH' else 4,color='88AFBC' if side!='insideH' else 'D9E3E6'))
 pr.append(borders)
 for i,data in enumerate(rows):
  r=t.add_row();prop=r._tr.get_or_add_trPr();prop.append(x('cantSplit'))
  if not i:prop.append(x('tblHeader',val=1))
  for j,(c,v,w) in enumerate(zip(r.cells,data,widths)):
   c.width=Cm(w);c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
   c._tc.get_or_add_tcPr().append(x('shd',fill='E2EEF2' if i==0 else ('F5F8FA' if i%2==0 else 'FFFFFF')))
   p=fmt(c.paragraphs[0],sz+5,0,0,A.RIGHT if j in nums else A.LEFT)
   txt(p,str(v),sz if i else min(sz,10.5),blue if i==0 else ink,i==0)
def running(p,l,r,footer=False):
 p.style='Normal'
 fmt(p,15,0,0,A.LEFT);p.paragraph_format.tab_stops.add_tab_stop(Cm(W),WD_TAB_ALIGNMENT.RIGHT)
 txt(p,l,9.5,grey,False,'微软雅黑');txt(p,'\t'+r,9.5,grey,False,'微软雅黑')
 if footer:
  p._p.append(x('fldSimple',instr='PAGE'));txt(p,'  /  ',10,grey);p._p.append(x('fldSimple',instr='NUMPAGES'))
 else:
  bd=x('pBdr');bd.append(x('bottom',val='single',color='8EB2B8',sz='7',space='5'));p._p.get_or_add_pPr().append(bd)
running(sec.header.paragraphs[0],'大数据管理与分析　大实验报告','纽约 Citi Bike　2025 年第三季度')
running(sec.footer.paragraphs[0],'Citi Bike　早高峰调度','',True)
title='纽约共享单车早高峰调度的分布式计算与回测'
doc.core_properties.title=title;doc.core_properties.author='Citi Bike Dispatch';doc.core_properties.subject='大数据管理与分析大实验';doc.core_properties.comments=''
p=fmt(doc.add_paragraph(style='Title'),32,3,6,A.CENTER);txt(p,title,18,blue,True)
p=fmt(doc.add_paragraph(),18,1,10,A.CENTER);txt(p,'课程项目交接版　　2026 年 12 月 18 日',11,grey,False,'微软雅黑')
sub('摘要')
para('每天早高峰前，如果最多能搬运 100 辆自行车，应该从哪些站调出，又该送往哪里？本实验用纽约 Citi Bike 的 15,344,656 条有效行程构建站点时序，比较两种预测方法，并在 1 千米范围内匹配供需。')
para('在 9 月的 22 个平日（周一至周五）中，四周均值方案有 21 天缓解了净流出压力，累计减少 1,338 辆，比上周同日方案多减少 377 辆。约三分之二的额外改善来自减少调出站的损失。在课程集群上，同一 Spark 程序由单节点扩展至四节点，计算耗时中位数从 72.03 秒降至 20.47 秒，加速 3.52 倍。')
para('数据处理由 Java MapReduce 和 Spark 完成，DuckDB 独立复算，Python 根据空间邻域生成调运清单。离线网页可回放指定日期的方案，逐站核对建议和实际借还差额。')
h('1　为什么选择早高峰',False)
para('将每天的借车事件按纽约当地小时分组，分别计算平日和周末的均值。平日 8 时至 9 时平均借出 12,271 辆，约为周末同时段的 3 倍。早晨的集中出发给站点带来的压力，取决于同时有多少车被归还。')
fig('time','图 1　7—9 月按小时统计的日均借车量，阴影标出 07:00 至 09:00，横轴为当地小时')
para('研究把两个小时内借出多于归还的部分定义为净流出压力。公开行程只记录已发生的骑行，无法得知站点原有库存和未能借到车的人数。因此，以下结果衡量历史借还分布下的压力变化，不能直接换算成新增订单。')
h('2　从原始行程到站点时序')
sub('2.1　样本范围与清洗')
p=fmt(doc.add_paragraph());p.paragraph_format.first_line_indent=Pt(24)
txt(p,'根据 ');link(p,'Citi Bike 数据说明','https://citibikenyc.com/system-data',11.5);txt(p,'，从');link(p,'官方月度归档','https://s3.amazonaws.com/tripdata/index.html',11.5);txt(p,'下载 2025 年 7、8、9 月纽约行程。三个月分别包含 5、6、6 个 CSV 分片，合计 3,006,543,269 字节。每个分片记录来源、字节数和 SHA-256，复算前按清单逐一核对。')
caption('表 1　数据清洗与评估样本的形成')
table([['处理环节','数量','统计口径'],['原始行程','15,397,033','剔除 17 行表头，覆盖 92 个自然日'],['剔除行程','52,377','起点或终点编号缺失，占原始行程的 0.34%'],['有效行程','15,344,656','无非法时间、完全重复或同编号冲突记录'],['历史站点编号','2,296','仅用 7—8 月记录建立站点目录'],['归并后站点','2,224','合并 72 组同名、近距离的别名'],['评估站点日','48,928','固定 2,224 站，逐日评估 9 月的 22 个平日']],[3.45,3,9.75],[1])
sub('2.2　按借车和还车各自的时刻计数')
para('每条行程产生两个事件。例如，08:58 借出、09:07 归还的行程，只有借出进入早高峰。跨日行程也按各自日期入账。全量汇总得到相同的借出和归还总数，各为 15,344,656 次。只有 1 个事件的坐标无效，保留其计数，估计站点位置时跳过该坐标。')
para('季度边界处的统计受样本范围限制。例如，6 月底出发、7 月初归还的行程可能未包含在这批文件内。全季度借还总量相等，不能据此认为每个小时的流入和流出都被完整观测。')
sub('2.3　零米调度暴露了站点编号问题')
para('初版清单出现了从 6364.1 到 6364.10 的调运建议。两个编号都指向 6 Ave & W 34 St，坐标重合。直接按编号匹配，会把同一地点的借还拆到两端，产生没有实际意义的调运。')
para('将编号保留为文本，以历史经纬度中位数定位。名称去除首尾空格并忽略大小写后须相同，编号仅差小数末尾一个零且相距不超过 1 米的合并 68 组，仅差末尾下划线且相距不超过 40 米的合并 4 组。每组均保留编号与距离，便于复核。')
para('9 月新增的 16 个编号没有历史预测依据，其 466 个高峰事件未进入固定站点评估。结论适用于已有站点，新站的冷启动问题仍需另行处理。')
h('3　如何生成并评价调度建议')
sub('3.1　每天只使用此前可见的数据')
para('以当地时间 07:00（含）至 09:00（不含）为窗口，用 d(i,t) 表示站点 i 在日期 t 的借出量减去归还量。正值表示净流出，负值表示净流入。按日滚动预测，历史窗口内没有借还事件的站点日记为零。')
caption('表 2　三种方案使用的信息和决策规则')
table([['方案','站点净流出预测','用途'],['不调度','无需预测，所有站点调入和调出均为零','衡量原始压力'],['上周同日','直接使用 d(i,t−7)','保留最近一周的变化'],['四周均值','对前 7、14、21、28 天的 d 取算术平均','减弱单个异常日的影响']],[2.55,8.4,5.25],[],10.5)
para('例如，预测 9 月 17 日只用 8 月 20 日、27 日与 9 月 3 日、10 日的历史值。两种预测都是线性的，先按原始编号核对输出，再按别名合并并取整，避免逐个编号提前取整损失小数。当天实际借还只在方案确定后用于评分。')
sub('3.2　先筛站点，再分配车辆')
para('将站点从地球表面正交投影到局部东西、南北平面，按边长 1 千米划格。投影距离不超过空间弦长，弦长不超过球面距离。因此，球面距离在 1 千米以内的站点只可能位于本格或八个相邻格。最后用 Haversine 公式剔除球面距离超过 1 千米的站点对。')
para('按预测净流出从高到低处理接收站，按距离从近到远选取预测净流入的调出站，同值按编号排序。供需量分别取绝对值后向下取整，每次调运量取剩余需求、可调出量、全网剩余预算三者的最小值。每次扣减供给和预算，未满足部分记录原因。该贪心规则便于解释，但不保证全局最优。')
sub('3.3　全网压力必须计入调出站的代价')
para('设 b(i,t) 为调入量减调出量，全网之和为零。用实际净流出 d 计算调度后的剩余压力 P，无调度时令所有 b 为零得到基线 P₀。')
eq('P(t) = ∑ᵢ max{ d(i,t) − b(i,t), 0 }　　　 Δ(t) = P₀(t) − P(t)')
para('Δ 为正表示改善，负值表示调度加重压力。累计改善率用各日 Δ 之和除以各日基线之和。预测误差另用平均绝对误差（MAE）衡量，即对全部站点日的预测值与实际值之差取绝对值后求平均。')
h('4　回测结果与预算约束')
para('9 月共评估 22 个周一至周五，保留节假日。两种预测方案每天都调满 100 辆。四周均值的 MAE 比上周同日低 15.37%，有 18 天的压力减少量更大，另有 4 天未超过上周同日方案。')
caption('表 3　固定每日 100 辆预算下的累计表现，压力与减少量单位均为辆')
table([['方案','MAE','剩余压力','调入站减压','调出站增压','净减少量','改善率'],['不调度','—','166,625','0','0','0','0.00%'],['上周同日','3.965','165,664','1,669','708','961','0.58%'],['四周均值','3.356','165,287','1,795','457','1,338','0.80%']],[2.42,1.55,2.42,2.55,2.55,2.51,2.2],range(1,7),10.5)
sub('4.1　额外改善主要来自调出站')
para('四周均值在调入站多缓解 126 辆压力，同时将调出站的新增压力从 708 辆降至 457 辆，少损失 251 辆。后者占两种方案净差额的 66.6%。这说明只比较接收站能否得到补车，会漏掉选择调出站带来的大部分差异。')
fig('days','图 2　四周均值方案在 9 月各测试日的净减少量，横轴为日，9 月 1 日为唯一负值')
sub('4.2　为何多数日期改善，累计改善率却只有 0.80%')
para('一辆车最多抵消一个单位的净流出。22 天共调运 2,200 辆，即使每次调运都有效且没有调出损失，最多也只能消除 166,625 辆基线压力的 1.32%。实测 1,338 辆相当于这个理论上限的 60.82%。')
caption('表 4　不同日预算下，22 天累计减少的压力（辆）')
table([['每日调运上限','0 辆','50 辆','100 辆','200 辆','500 辆'],['上周同日','0','501','961','1,924','4,845'],['四周均值','0','677','1,338','2,746','6,969']],[3.4,2,2.5,2.75,2.75,2.8],range(1,6),11)
note('两种方法的累计改善都随预算增加。由于没有车辆运输成本和道路行驶时间，无法据此确定经济上最优的预算。')
h('5　两次调度的逐站复盘')
sub('5.1　9 月 17 日，100 辆车带来 92 辆净改善')
para('当天的 10 条建议覆盖两个接收站，共调运 100 辆车。西 43 街第十大道站预测净流出 75.5 辆，实际为 88 辆，接收 75 辆。东 6 街 B 大道站预测为 59.25 辆，实际为 60 辆，受剩余预算限制只接收 25 辆。')
fig('routes','图 3　9 月 17 日两组调运路线。数字为各站调出辆数，两图分别以接收站为原点')
para('以首条建议为例，从 W 41 St & 8 Ave 向 W 43 St & 10 Ave 调运 5 辆，站间距离 563.8 米。调出站实际只净流入 3 辆，移出 5 辆就会增加 2 辆压力。全部调出站合计增加 8 辆压力，全网压力从 9,179 辆降至 9,087 辆。')
para('图中连线表示站点之间的调运关系，实际道路可能绕行。模型把预测净流入当作可调出的上限，站点在早高峰开始前能否拿出这些车，仍需库存快照验证。')
sub('5.2　9 月 1 日，原有的平日规律失效')
p=fmt(doc.add_paragraph());p.paragraph_format.first_line_indent=Pt(24)
txt(p,'9 月 1 日是周一，也是美国');link(p,'劳工节','https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/#url=2025');txt(p,'。全网早高峰借车量只有 5,542 次，比此前四个周一平均的 18,326 次低 69.8%。模型沿用普通周一的规律，三个接收站的需求均被高估。')
caption('表 5　9 月 1 日四周均值方案的全部接收站（辆）')
table([['站点','预测净流出','实际净流出','调入量','有效减压'],['W 44 St & 11 Ave','47.75','10','47','10'],['W 43 St & 10 Ave','43.50','9','43','9'],['E 7 St & Ave B','37.00','5','10','5']],[5.3,3,3,2.3,2.6],range(1,5),10.5,45)
para('接收站合计只减压 24 辆，调出站却增加 51 辆压力，全网从 2,155 辆升至 2,182 辆。把预算减至 50 辆后，增压缩小至 2 辆。该案例提示节假日需要单独验证，单日观测还不足以把全部误差归因于假期。')
h('6　分布式实现与正确性验证')
sub('6.1　三个作业分别按什么键分组')
para('本地使用 Hadoop 3.3.6 的 LocalJobRunner 运行 Java MapReduce。三个作业依次改变分组键，先保证同行程只计一次，再把跨时段的借还分别计入站点，最后让一个站点的历史数据进入同一组。')
caption('表 6　本机全量 MapReduce 作业，Shuffle 按十进制 MB 计')
table([['作业','分组键与计算内容','输出行数','Shuffle / MB','用时（秒）'],['A　清洗','行程编号，去重并排除冲突','15,344,656','3,321.21','160.363'],['B　聚合','站点、日期、小时，借还分别求和','3,365,727','595.55','61.293'],['C　预测','站点，按日期取历史窗口','50,512','84.18','6.108']],[2.0,6.25,2.55,3.05,2.35],[2,3,4],10)
note('作业 C 输出 2,296 个原始编号各 22 天的预测。归并后才得到表 1 的 48,928 个站点日。')
para('本机使用 Windows、JDK 21、i5-12600KF 和 16 GB 内存。初次并发运行两个 Reduce 任务时，Shuffle 缓冲区导致堆内存不足。保留四个分区，将并发度调为两个 Map 和一个 Reduce 后完成全量计算，合计用时 227.764 秒。')
sub('6.2　独立复算与边界测试')
para('本地写出中间结果供后续调度和验证，而集群计时只落盘站点摘要。两者的执行引擎和输出量都不同，因此只在相同 Spark 程序的各组之间计算加速比。')
para('用 DuckDB 1.4.3 从原始 CSV 独立执行 SQL，先比较行数，再用保留重复次数的 EXCEPT ALL 比对内容。3,365,727 条小时记录与 50,512 条预测均为零差异。另构造 8 条小样本，覆盖缺站、非法时间、重复和编号冲突，最终保留 3 条。调度模块的 5 项测试覆盖预算限制、跨格邻居、孤立站、随机样本及滚动预测与守恒。')
sub('6.3　两项优化能否缩短耗时')
para('作业 B 的借还计数按分量相加，允许先在 Map 端用 Combiner 合并。固定 7 月 1 日的 121,097 条行程，每组预热后交替测量三次，输出均为 34,316 行且摘要一致。开启后 Shuffle 从 6,779,294 降至 2,375,162 字节，减少 64.96%，耗时中位数却从 1.087 秒变为 1.091 秒。小样本中尚未观察到时间收益。')
para('空间匹配也各预热一次、正式测三次。网格法与全量枚举找到了完全相同的 34,782 对邻居。距离计算次数由 2,471,976 降至 89,661，减少 96.37%，建图耗时中位数由 2.133 秒降至 0.095 秒，约快 22.5 倍。')
h('7　固定输入下的集群加速实验')
sub('7.1　固定每台机器的配额，比较三种节点规模')
para('测试时默认 HDFS 与 YARN 入口不可用，因此由 Slurm 分配物理节点，启动 Spark 3.3.1 独立集群。每节点申请 6 核、12 GiB 内存，运行 1 个执行器，配 4 个计算核和 5 GiB 堆。首节点另运行 2 GiB 的驱动程序。三组共用同一 JAR，三次数据重分区均固定为 64 个分区。')
para('Spark 复用 Java 解析器，两次 reduceByKey 分别按行程编号去重、按站点小时汇总。借出和归还用同一个整数的高、低 32 位存储，单项容量足以容纳本季总量。最后用 groupByKey 按站点汇集小时记录并预测。')
para('提前在各节点放置校验一致的 17 个分片，每轮只处理一份逻辑输入。计时从读取 CSV 开始，包含按行程去重、按站点小时聚合、按站点预测、排序并写出校验摘要。排队、分发、启动、全量明细导出和网页展示均在计时之外。单机基线取同一 Spark 程序在一个节点上的耗时。')
caption('表 7　每组预热一次，随后正式运行三轮。耗时单位为秒')
table([['节点','作业号','预热','第 1 轮','第 2 轮','第 3 轮','中位数','加速比','效率'],['1','477','79.121','72.936','71.778','72.030','72.030','1.00','100.00%'],['2','478','44.891','38.742','37.767','38.072','38.072','1.89','94.60%'],['4','479','26.096','20.645','20.468','20.380','20.468','3.52','87.98%']],[1.25,1.63,1.86,1.85,1.85,1.85,2,1.7,2.21],range(9),10,46)
fig('perf','图 4　实测中位数与理想耗时。加速比为单节点耗时除以当前耗时，效率为加速比除以节点数')
sub('7.2　四节点为什么没有达到四倍加速')
para('四节点耗时比单节点缩短 71.58%，比理想的 18.01 秒多 2.46 秒。三组每轮写出的 Shuffle 数据均约 1,576 MB，远程读取量中位数却依次为 0、788 和 1,182 MB。节点越多，跨机取数越多，同时每轮仍需完成 285 个任务的调度、阶段同步和结果收集。')
para('三组中最慢任务的时长中位数依次为 2.293、2.359 和 2.252 秒，增加节点并未同步缩短单个长任务。远程读取和阶段等待都可能限制扩展效率，当前计数器无法将额外的 2.46 秒精确分摊给各项开销。')
h('8　结果复核、系统演示与结论')
sub('8.1　如何确认多台机器确实参与了同一轮计算')
para('用 Slurm 作业号关联资源分配和 Spark 事件。四节点作业 479 的第 2 轮中，节点 01 至 04 分别完成 63、79、74 和 69 个任务，合计 285 个。单节点作业 477 使用节点 05，双节点作业 478 使用节点 06 和 07。')
para('按站点对小时计数与预测逐键排序，生成 SHA-256 摘要，再对排序后的站点摘要汇总。三组共 12 轮（含预热）均与独立核验过的本地参考结果一致，失败任务为零。早期试跑作业 472 未正常结束，未纳入统计，四节点组重新完整运行。')
para('三组使用不同主机，部分运行时段重叠。程序没有缓存计算结果，但操作系统可能保留文件缓存。每组仅三次正式测量，因此 3.52 倍适用于本次数据量和资源配置，不能据此推算十节点性能或包含数据分发的总耗时。')
sub('8.2　离线演示与复现入口')
para('在浏览器中打开 results/index.html。在“调度工作台”选择 9 月 17 日、四周均值和 100 辆，核对首条路线后点击“查看当天实际”。在“历史回测”切换至 9 月 1 日，将预算改为 50 辆。最后进入“集群性能”查看三轮耗时。')
caption('表 8　复核材料，路径相对于仓库根目录')
table([['复核内容','文件或操作'],['原始数据来源与站点归并','results/manifest.json、results/aliases.csv'],['逐日效果与调运明细','results/backtest.csv、results/routes.csv'],['逐轮计时与节点任务数','results/cluster/trials.csv、results/cluster/summary.json'],['重新核算报告指标','在项目目录执行 python scripts/audit_report.py'],['完整重跑','参见《运行说明.md》和《集群运行说明.md》']],[5.1,11.1],[],10.5,42)
sub('8.3　结论与改进方向')
para('本次实验在四节点上将计算耗时缩短了 71.58%，调度方案则在 22 个测试日中有一天加重了压力。计算加速能为重复评估多套参数节省时间，但调度质量仍取决于需求预测和供给约束。')
para('在固定预算下，选择合适的调出站和预测接收站需求同样重要。后续应增加节假日样本，在新的日期上比较保守预算与常规预算。若要用于实际运营，还需接入出发前库存、空桩数和道路时间，检验每条建议是否有车可调、有位可停，并能在早高峰前送达。')
p=fmt(doc.add_paragraph(),16,5,0,A.LEFT)
txt(p,'数据来源　',10,grey,True)
for i,(name,url) in enumerate([('Citi Bike 行程数据','https://citibikenyc.com/system-data'),('纽约市行政区边界','https://data.cityofnewyork.us/City-Government/Borough-Boundaries/gthc-hcne'),('美国人事管理局节假日表','https://www.opm.gov/policy-data-oversight/pay-leave/federal-holidays/#url=2025')]):
 if i:txt(p,'　',10)
 link(p,name,url,10)
doc.save(out/'report.docx')

