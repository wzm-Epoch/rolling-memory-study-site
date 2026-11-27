## 一个结果为何在探针里只出现一次？

继续上一章。从新请求中取线索，区分候选与证据，最后跟踪 `ToProbe` 投影所用的数据结构。先预测相同 ID 出现在两个条带时，哪份摘要会保留下来。

### 线索、候选与证据

1. 输入 `[demo] cache miss`。`rawCue` 留下原始工作区锚供交付排序使用，`query` 剥锚后为 `cache miss`，交给检索。可以对照锚文件的空正文回退。 [两份字符串](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L734) · [剥锚实现](?file=internal%2Fmemory%2Frecall%2Flocus_scope.go#L75)
2. `topK` 是交付深度相关值。此处通常先取 `max(3×topK,20)) 个候选。当语料单元数达到 2,048，改用 `max(topK+4,12)`。假设进入这里时 `topK=10`，两个分支的候选深度分别为 30 和 14。 [取得深度](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L724) · [候选深度](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L763)
3. 返回的候选是切片。代码把 `hits[:0]` 当作长度归零的输出切片，顺序遍历后追加允许进入证据流的元素。Noetic 层或带对应 ID 前缀的命中被这一层移出证据流，后续有独立的引用补齐路径。 [原地筛选](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L786) · [引用补齐](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L802)
4. 组装出的条带可按原始工作区锚稳定分区，再应用交付上限。探针拿到这些条带，顺序遍历节点并用 map 记录已见 ID。 [构建结果](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1475) · [交付处理](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1484) · [探针遍历](?file=internal%2Fmemory%2Frecall%2Fresult.go#L70)

### 手算三个节点

假设进入 `ToProbe` 时，第一条带含 A 和 B，第二条带含 A 的另一种呈现。三个内容分别为「cache miss 初始记录」「清空缓存观察」「cache miss 重复呈现」。这些是用于理解投影的输入，节点排序由上游完成。

| 迭代位置 | 当前 ID | `seen` 的键 | `hits` 顺序 |
| --- | --- | --- | --- |
| 第一条带第一个节点 | A | A | A 的初始记录 |
| 第一条带第二个节点 | B | A、B | A 的初始记录、B |
| 第二条带第一个节点 | A | A、B | A 的初始记录、B |

`seen` 使用 `map[string]struct{}` 表示集合。输出顺序由两层切片循环决定，map 只用于判断成员关系。首次遇到的节点提供摘要，代码将摘要压缩到 160 字符限制内。有效条目累计到 12 后，两层循环都可提早结束。原有 `Result.Bands` 保留。 [集合与遍历](?file=internal%2Fmemory%2Frecall%2Fresult.go#L69) · [生成摘要](?file=internal%2Fmemory%2Frecall%2Fresult.go#L78) · [停止条件](?file=internal%2Fmemory%2Frecall%2Fresult.go#L98)

### 复杂度怎么数？

设遍历了 `B_v` 个条带和 `N_v` 个节点，`G` 为缺口键数，`U≤12` 为实际输出条目数。在平均常数时间 map 操作的前提下，结构遍历用 `O(B_v + N_v + G)` 时间，额外占用 `O(U + G)` 个条目。若要把变长字符串纳入估算，还需计入每次 ID 的哈希与转换，以及至多 12 项摘要的字符串处理成本。这是探针投影的上界说明，前面的索引检索和候选评分各有独立成本。 [完整投影入口](?file=internal%2Fmemory%2Frecall%2Fresult.go#L67) · [遍历缺口](?file=internal%2Fmemory%2Frecall%2Fresult.go#L107)

在空库用例中，原测试断言 probe 的文本能解析为 JSON，且保留 `hits` 字段。上表的重复 ID 例子是按投影函数手工推演的。 [空库投影断言](?file=internal%2Fmcp%2Fmcp_test.go#L424)


### 区分候选深度与交付上限

[候选深度](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L373)会考虑原始命中限额、条带上限和正分页偏移。[交付裁切](?file=internal%2Fmemory%2Ffacade%2Frecall_dedupe.go#L24)发生在排序和分组之后。它先取条带页窗口，再按总节点预算修改条带，并按留下的节点 ID 过滤原始命中。已有的缺失位由[上游结果组装](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1480)决定。 [分页与限额测试](?file=internal%2Fmemory%2Ffacade%2Flocal_recall_test.go#L84)


### 原文不可读时，候选名额怎样计算？

[快照候选入口](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2753)先把内核命中变为带 ID 和分数的候选。[客户端原文读取](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L430)再按 ID 加载来源，无法读取时保留缺口标记。假设已探查的顺序是「来源缺失、可读 A、可读 B」，可用上限为 1，[截取结果](?file=internal%2Fmemory%2Flocalvault%2Flocal_candidates.go#L6)会保留「来源缺失、可读 A」。返回两项，其中一项是诊断缺口。[候选测试](?file=internal%2Fmemory%2Flocalvault%2Flocal_candidates_test.go#L31)

带内建 Vault 的快捷分支会检查上下文，再调用[快照检索](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L380)。该内核入口没有接收本次请求的上下文。进入原文读取前、逐条加载期间还会再检查取消。[分支与取消判断](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L406)


### 更新结果如何盖过旧基线？

[快照检索分流](?file=internal%2Fmemory%2Flocalvault%2Fcore_engine_csr.go#L273)决定用文字提取还是现成查询包。[核心引擎](?file=internal%2Fcore%2Fpipeline.go#L940)分别查询基线和增量。有遮蔽集合时，基线正上限会加上遮蔽 ID 数，给过滤后留下余量。

假设基线候选为 A(9)、B(8)、C(7)，增量为 B(5)、D(7)，遮蔽集合为 {B}，请求前三项。先录入增量 B、D，再录入未被遮蔽的基线 A、C。分数降序、同分按 ID 升序，返回 **A、C、D**。B 的旧分数 8 已被遮蔽，新版本分数 5 在本页之外。 [候选合并](?file=internal%2Fcore%2Fpipeline.go#L1795)

[磁盘基线集成测试](?file=internal%2Fcore%2Fdelta_overlay_test.go#L11)写出基线后再打开，验证被替换和删除的旧词查不到，而替换后的词与新增词可以检索。


### 为什么同样的命中质量能排出不同顺序？

下面只沿 `searchBaseWithPositions` 未分流到簇管线的路径手算。假设查询有三个索引原子，质量分别为 3、2、5。候选 A 命中前两个，文档总质量为 10，同句最近槽位差为 1。候选 B 只命中第三个，文档总质量为 5。两者共享质量均为 5，查询总质量为 10，候选池的最大覆盖比例为一半。 [分流条件](?file=internal%2Fcore%2Fpipeline.go#L964) · [共享覆盖系数](?file=internal%2Fcore%2Fpipeline.go#L1147)

A 的词对调和质量是 2.4，槽距为 1 时指数权重为 1，再乘覆盖剩余比例 0.5，得到 1.2 分邻近加成。B 只有一个命中原子，邻近加成为 0。假设关闭收缩加成和扩散，且回退钩子未改动候选。 [位置加分入口](?file=internal%2Fcore%2Fpipeline.go#L1056) · [词对计算](?file=internal%2Fcore%2Fpipeline.go#L1341) · [回退钩子](?file=internal%2Fcore%2Fpipeline.go#L1110)

| 模式 | A 的直接能量 | B 的直接能量 | 排序 |
| --- | --- | --- | --- |
| 共享信息 | 5 + 1.2 = 6.2 | 5 | A、B |
| 能量密度 | 5² / 10 + 1.2 = 3.7 | 5² / 5 = 5 | B、A |

如果池中新增一个完整命中三个原子的候选，最大覆盖达到 1，整池的邻近加成一起归零。允许扩散时，基础路径按直接能量安排一跳种子，并从一跳发现的非直接候选中选二跳种子。最终按直接、一跳和二跳三个分量之和排序，数值同分按 ID 升序。 [能量模式](?file=internal%2Fcore%2Fpipeline.go#L1037) · [二跳种子](?file=internal%2Fcore%2Fpipeline.go#L1085) · [命中排序](?file=internal%2Fcore%2Fpipeline.go#L1112)

宽位置测试故意构造只在压缩表示中显得相近的词对，要求宽位置分支拒绝这组匹配。这是原仓库测试，上面的能量对照是按实现手算。 [宽位置测试](?file=internal%2Fcore%2Fwide_relation_slot_exactness_adversarial_test.go#L57)


### 同分种子怎样共享扩散预算？

假设基础路径做一跳传播，种子按能量排序为 A(8)、B(8)、C(6)，预算是一次桥展开。A 与 B 各有一个有效的非查询桥，都能到达 X。A 的桥质量为 2，B 的为 3。假设 A、B 的文档总质量均为 10，X 为 8，时间核未启用。使用一跳透射率 1/e，两条路径的贡献分别是 2/e 和 3/e。X 的一跳分量取较大的 **3/e**。 [一跳调用](?file=internal%2Fcore%2Fpipeline.go#L1085) · [桥公式](?file=internal%2Fcore%2Fpipeline.go#L1571) · [路径合并](?file=internal%2Fcore%2Fpipeline.go#L1577)

A 的桥使剩余预算归零。B 同属这个能量为 8 的种子组，仍会展开。C 属于下一组，进入下一组前的预算检查会停止。每个有效桥最多扣一个预算单位，倒排列表中的邻居数量不单独扣费，因此预算无法直接限制扫描的倒排行数。 [按能量识别组](?file=internal%2Fcore%2Fpipeline.go#L1533) · [桥预算扣减](?file=internal%2Fcore%2Fpipeline.go#L1557)

### 簇检索从哪些词开始收集证据？

基础入口先检查簇管线能否启用。该判断由索引状态和评分选项决定，两个扩散预算只控制基础路径中对应的扩散工作。进入簇管线后，先整理查询哈希并建立词项到组号的关系，再收集每组匹配的文档、锚文档和锚日期。初步标记为广覆盖的伴随词会让组留下一个标志。随后还有一条针对窄专名组根的例外，可以让该词继续向本轮的锚集合贡献证据。 [模式判断](?file=internal%2Fcore%2Fpipeline_state.go#L1478) · [查询分组](?file=internal%2Fcore%2Fpipeline_cluster.go#L122) · [组文档与锚证据](?file=internal%2Fcore%2Fpipeline_cluster.go#L376)

启用锚门时，当前查询至少需要一个已入索引且质量严格大于 2 的原子。没有就回退到该查询的普通候选处理。有锚时，后续候选生成把质量在 (0, 2] 且符合该分支条件的背景词暂存起来，再用它们检查已有的词项候选。这里的门槛与前面组文档统计使用的高文档频数门槛各有自己的代码位置。 [锚门入口](?file=internal%2Fcore%2Fpipeline_cluster.go#L65) · [背景词暂存](?file=internal%2Fcore%2Fpipeline_cluster.go#L900) · [已有候选回放](?file=internal%2Fcore%2Fpipeline_cluster.go#L995) · [无锚回退测试](?file=internal%2Fcore%2Fanchor_gate_test.go#L65)


### 同一组为什么要算两次日历凝聚度？

两次计算共用观测值，即 `groupDays[g]` 中的锚日期数。总体凝聚度 `kappaOcc` 把全部匹配文档数传给期望公式，锚凝聚度 `anchorKappa` 只传锚文档数。假设估计器的活跃日数为 4，某组匹配 4 篇文档，其中 2 篇锚文档落在同一天。独立均匀分布下，4 次提及预计占据 2.734375 天，2 次预计占据 1.75 天。代入“1 − 观测天数 / 期望天数”后，得到约 **0.6343** 与 **0.4286**。 [两套口径](?file=internal%2Fcore%2Fpipeline_cluster.go#L416) · [精确期望](?file=internal%2Fcore%2Fcalendar_occupancy.go#L20)

锚选出以后，半日和整日边界服务于两个不同判断。以存在有效时钟的文档为例，最近锚时差恰好 12 小时，满足结构门的时间保护。时差恰好 24 小时，则不满足外围组折扣的时间豁免。候选仍可通过直接锚文档或已标记的簇取得结构保护。 [最近锚时差](?file=internal%2Fcore%2Fpipeline_cluster.go#L574) · [两种边界](?file=internal%2Fcore%2Fpipeline_cluster.go#L589) · [候选结构门](?file=internal%2Fcore%2Fpipeline_cluster.go#L654)

### 背景词能给谁补分？

簇管线先对每个查询词计算权重，并把组内最大的值存入 `groups`。启用锚门时，符合条件的背景词被暂存，暂时跳过该词的倒排扫描。假设 A 同时命中稀有锚词和背景词，B 只命中背景词，并且这个例子里没有其他候选来源。锚词把 A 加入 `lexUnits`。回放随后在 A 的文档条目里查背景词，以缓存的查询侧权重计算该匹配。B 在这一步不会被新建为词项候选。后续簇扩展仍可能到达 B。 [组权重与背景分类](?file=internal%2Fcore%2Fpipeline_cluster.go#L893) · [候选生成](?file=internal%2Fcore%2Fpipeline_cluster.go#L931) · [背景词回放](?file=internal%2Fcore%2Fpipeline_cluster.go#L995)

原测试用两套引擎开关锚门，要求首名都为 `anchor`，且其最终能量完全相同。另一项测试检查没有锚时的回退。 [首名及分数断言](?file=internal%2Fcore%2Fanchor_gate_test.go#L39) · [无锚回退测试](?file=internal%2Fcore%2Fanchor_gate_test.go#L65)


### 词汇分和查询覆盖率为什么分开算？

假设一个多组查询的查询总质量为 10。某个候选只匹配一组，有效匹配质量已计入词频加成，得到词汇分 6。又假设它有真实条目、原始词频至少为 3，且该组未分离，那么 `docRepeats` 返回 1。估计查询覆盖时，先用 6 除以 2 得到覆盖分子 3，再除以 10 得到 0.3。候选仍保留原有词汇分。若另一个多组匹配候选的覆盖率为 0.7，且它是全池最高值，剩余比例就是 0.3。 [词汇和核心词汇的汇总](?file=internal%2Fcore%2Fpipeline_cluster.go#L1112) · [单组匹配校正](?file=internal%2Fcore%2Fpipeline_cluster.go#L1121) · [剩余比例](?file=internal%2Fcore%2Fpipeline_cluster.go#L1138)

词汇分包含分离片段。核心词汇分仅累加未分离的匹配，并决定哪些文档成为初始时空传播的种子。剩余比例缩放基础时空传播和句内邻近分。强种子向具有主题关联的弱邻居传递核心差值，还有独立条件，所以最高覆盖率达到 1 时，其他传播证据仍可能存在。 [核心种子](?file=internal%2Fcore%2Fpipeline_cluster.go#L1117) · [基础传播与核心差值](?file=internal%2Fcore%2Fpipeline_cluster.go#L1236) · [句内邻近与协同](?file=internal%2Fcore%2Fpipeline_cluster.go#L1456)

### 同一个词对怎样提供两种证据？

词对倒排先给每个命中文档累加直接短语分，同时加总这些文档的归一词汇分。第二次扫描为单篇文档计算外部佐证，先从总和中扣掉该文档自己的贡献。假设只有 A、B 命中同一个词对，词汇分分别为 6 和 4，查询总质量为 10。那么 A 的外部证据是 0.4，B 的是 0.6。各自再按平滑对数、结构门、词对质量和分母 `1 + 2` 换算为附加分。 [两遍词对倒排](?file=internal%2Fcore%2Fpipeline_cluster.go#L1183) · [并入实体分](?file=internal%2Fcore%2Fpipeline_cluster.go#L1676) · [进入最终选择器](?file=internal%2Fcore%2Fpipeline_cluster.go#L1698)


### 最稀有的单组和整个组合差多少？

高阶收缩给查询组分配二进制位，倒排扫描通过按位或记录各文档命中的组。对目标位图 `mask`，`mask &^ other == 0` 表示另一文档包含目标的全部组，即使它还命中额外组。联合频数扫描所有被相关倒排触及的文档，得分则只写给满足已有分数和组数门槛的活动文档。超过 64 组时，代码逐字执行相同的包含判断。 [活动文档门槛](?file=internal%2Fcore%2Fpipeline_cluster.go#L1926) · [单字包含判断](?file=internal%2Fcore%2Fpipeline_cluster.go#L1967) · [多字包含判断](?file=internal%2Fcore%2Fpipeline_cluster.go#L1845)

假设普通轮某个三组组合的最小组频数为 8，联合频数为 2，组合质量为 3，该轮总组质量为 5，候选的结构门为 1。平滑频数比是 9/3，收缩量为 `ln(3) × 3/5`。再乘二跳尺度 `1/e²` 与 `max(1, 3)`，实体分增加约 **0.2676**。若联合频数达到 8，该组合就没有收缩加分。 [频数条件与增益](?file=internal%2Fcore%2Fpipeline_cluster.go#L1973) · [普通轮入口](?file=internal%2Fcore%2Fpipeline_cluster.go#L2028) · [刚性附加轮](?file=internal%2Fcore%2Fpipeline_cluster.go#L2086)

### 选入一篇文档后，第二名为什么会变？

选择器用最大堆管理候选。首次弹出时补算结构分，还会依据当前已选集合刷新剩余价值。只要该记录的计算轮次落后于已选条数，就更新后重新入堆。`coverage[g]` 是已选结果里组 `g` 被覆盖的次数，查询匹配的余量按 `exp(-coverage[g])` 缩放，再除以 e。 [剩余价值](?file=internal%2Fcore%2Fpipeline_select.go#L651) · [堆顶过期刷新](?file=internal%2Fcore%2Fpipeline_select.go#L708) · [入选后记覆盖](?file=internal%2Fcore%2Fpipeline_select.go#L770)

假设 A 首先入选并覆盖组 X。B 只匹配 X，匹配质量为 4，余量外的已算分是 6。C 只匹配 Y，匹配质量为 3，余量外已算分是 6.2。假设两者都没有近锚补充加分，也未触发邻居惩罚。选 A 前，B 与 C 分别约为 7.472 和 7.304。选 A 后，B 的余量变成 `4/e²`，总分约为 **6.541**，C 保持 **7.304**。这时 C 先出。最终返回的 `Energy` 由缩放后的 `Direct`、`Hop1` 和 `Hop2` 相加。 [查询余量指数](?file=internal%2Fcore%2Fpipeline_select.go#L654) · [最终分量](?file=internal%2Fcore%2Fpipeline_select.go#L731)


### 同一句的证据怎样改变结构分？

查询侧先用已匹配组的质量除以全查询质量。文档侧先计算全文纯度，再比较含匹配组的活动句。每个活动句里的同组条目只保留最大质量，句子总量也包含该句中未命中的组。全文和句内分母都加上语料的平均句能作为先验。 [活动句的标记与统计](?file=internal%2Fcore%2Fpipeline_select.go#L325) · [句组权重折叠](?file=internal%2Fcore%2Fpipeline_state.go#L215) · [结构分公式](?file=internal%2Fcore%2Fpipeline_select.go#L388)

假设查询总质量为 10，候选命中的查询组质量为 6，全文总质量为 20，全文重叠质量为 5，先验为 2。查询覆盖率是 0.6，全文纯度约为 0.2273。若最佳活动句总质量为 6、重叠质量为 4，句内纯度就达到 0.5。以 0.5 计算结构分，得到 `6 × (√(0.6 × 0.5) + 0.6²/e) ≈ 4.081`。这个数是函数返回的结构增量，选择器还会乘该候选的结构门。 [候选结构门应用](?file=internal%2Fcore%2Fpipeline_select.go#L715)

词对邻近要求同一句。原测试分别将两个词放在句号 70,000 和 80,000，以及同句的相邻槽位。宽位置旁表保留真实句号，精确分支能识别前一对分处不同句。用例最终断言，分处不同宽句的总能量严格低于同句相邻的对照。 [旁表写入](?file=internal%2Fcore%2Fpipeline_state.go#L1726) · [精确位置分支](?file=internal%2Fcore%2Fpipeline_select.go#L49) · [宽位置对照测试](?file=internal%2Fcore%2Fwide_position_fidelity_adversarial_test.go#L16)

### 连续查询怎样复用候选数组？

假设上一轮激活文档 2、7，新一轮将遇到文档 7、9。重置步骤先沿上轮的触及列表清理 2、7 的候选，但保留各自匹配切片的容量。它也清空上轮活动簇的合计和计数。新一轮用新代次标记 7、9，遇到同一文档的第二次匹配时不会再次登记。若代次计数回到零，代码清空旧标签并从一开始。 [触及候选重置](?file=internal%2Fcore%2Fpipeline_state.go#L744) · [候选首次激活](?file=internal%2Fcore%2Fpipeline_cluster.go#L654) · [代次回绕](?file=internal%2Fcore%2Fpipeline_state.go#L765)

以上是同一有效簇索引里的查询间复用。若已有簇状态与当前索引对象或构建代次失配，入口会抛弃旧簇状态和查询暂存区，再尝试用挂起的基线和增量构建。 [构建代次检查](?file=internal%2Fcore%2Fpipeline_state.go#L1496) · [增量追加对照](?file=internal%2Fcore%2Fcluster_state_incremental_test.go#L24)


### 什么时候能直接共享旧词对索引？

先看增量门槛。假设旧文档顺序是 A、B、C，本次用同一个 ID 覆盖 B，并入新文档 D，且当前索引顺序为 A、C、B、D。按旧编号看，映射是 `[0, -1, 1]`。忽略被覆盖的负项，幸存编号仍严格递增。增量计划会扣掉旧 B，再把新编号 2 的 B 和 3 的 D 加入。此时无法直接共享原词对基线，因为旧 B 被扣减、C 也换了编号。词对倒排可以按新编号与本轮记录做双路归并。 [旧文档映射](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L443) · [单调条件](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L462) · [只追加分流](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L627) · [词对归并](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L567)

旧编号完全保留、没有删除时，构建器仍会检查增量尺寸。假设旧基线有 50 个词对键和 100 项成员记录，按代码口径估算为 1,200 字节。5 个增量倒排行估算为 120 字节，恰好一成，可以继续共享基线。增至 6 行时约为 144 字节，构建器会把旧基线和累计增量合并。查询阶段也能流式归并两路，不必先分配新切片。 [构建分流](?file=internal%2Fcore%2Fpipeline_state.go#L1792) · [预算判断](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L698) · [流式读取](?file=internal%2Fcore%2Fpipeline_state.go#L1416)

### 同一个时间桶等于同一个事件吗？

带正参考时刻的文档按精确时刻分桶，两篇同刻文档属于同一个桶。基础邻居遍历顺序是中心桶、较早一桶、较晚一桶、较早两桶、较晚两桶，之后再读扩展桶。事件组件可以覆盖多个桶，用相邻时间差是否严格超过阈值来划分。无时间文档有独立簇号，但没有有效时间桶或事件号。 [时间桶构建](?file=internal%2Fcore%2Fpipeline_state.go#L1835) · [邻居顺序](?file=internal%2Fcore%2Fpipeline_state.go#L1274) · [事件切分](?file=internal%2Fcore%2Fpipeline_state.go#L2748)

例如带时刻的桶依次为 100、110、120、130、230 秒。相邻间隔为 10、10、10、100 秒。对间隔取 `log1p` 后，均值约为 2.9522，标准差约为 0.9601。以 `expm1(均值 + 标准差)` 得到约 49.01 秒，只有最后的 100 秒间隔越过它，于是前四桶属于同一个事件组件，最后一桶另起一组。所有时刻加上同一个常数时，间隔和切分都保持一致。 [间隔统计](?file=internal%2Fcore%2Fpipeline_state.go#L1856) · [切分条件](?file=internal%2Fcore%2Fpipeline_state.go#L2756) · [时间桶原测试](?file=internal%2Fcore%2Fbucket_membership_test.go#L175)


### 一篇文档为什么要保存两种质量？

假设一篇文档有三个有效词项，原始质量分别为 4、2、3。前两个落在同一有效组，第三个在另一组。计算结构覆盖的文档总量时，每组取最大质量，所以得到 `4 + 3 = 7`。构造主题稀疏行时，每个词项各占一列，平方和为 `4² + 2² + 3² = 29`。两类数据都从同一份词项质量读取。 [主题行与范数](?file=internal%2Fcore%2Fpipeline_state.go#L1996) · [文档组总量](?file=internal%2Fcore%2Fpipeline_state.go#L2021)

主题相似度计算共享词项的余弦，并以来源信号设下限。假设有 100 篇文档，两个文档唯一共享的来源键在其中出现 10 次，归一化增益为 `−ln(10/100) / ln(100) = 0.5`，乘一跳系数后得到约 0.1839 的下限。若双方有直接引用或共同引用，来源增益可取 1。同一事件或直接时间邻居的文档对可以被缓存，未命中时仍调用同一相似度计算。并行背书使用各自暂存区。 [来源键增益](?file=internal%2Fcore%2Fpipeline_state.go#L2259) · [来源下限与相似度](?file=internal%2Fcore%2Fpipeline_state.go#L2270) · [稀疏行余弦](?file=internal%2Fcore%2Fsparse_vec.go#L379) · [缓存回退](?file=internal%2Fcore%2Fpipeline_state.go#L2165) · [工作线程暂存](?file=internal%2Fcore%2Fpipeline_state.go#L2186)

### 旧贡献怎样扣掉，词族变化又怎样处理？

以覆盖旧文档为例，默认模式先用上一代条目和旧词根还原旧贡献。每个命中族减少一个文档覆盖，并扣掉旧时刻键和伙伴次数；若旧文档含多个词族，还要减去这一份多族文档计数。随后用本代条目、当前时刻键和当前词根加入新贡献。相同计数键作有符号加法，归并结果为零就删除该键。总簇数未变时只重算这次触及的族，变了就重算全部族的权重。 [扣减旧文档](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L901) · [并入新文档](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L951) · [归并保留条件](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L248) · [权重刷新范围](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L977)

再看一篇内容未改的幸存文档。如果它的一组原始词对在旧词根下归为 (10, 20)，在新词根下归为 (10, 30)，默认模式会扣掉 `10→20` 和 `20→10`，再加入 `10→30` 和 `30→10`。旧新集合共有的根对不动。词项模式保存原始词项关系，更新族覆盖后再把伙伴映射到当前根求熵。存在变根幸存文档或总簇数变化时，该模式会刷新全部族权重。 [有序根对差集](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L815) · [默认模式重键](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L930) · [词项模式重键](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L1186) · [词项模式权重刷新](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L1262)

全量构建以每篇文档为单位，为每个命中族只计一次文档覆盖。默认模式同样先映射词族、去除同文档重复的根对，再生成压缩统计。原仓库的增量与全量对照分别覆盖混合更新、变根追加删除和词项伙伴口径。 [全量构建入口](?file=internal%2Fcore%2Fpipeline_state.go#L2654) · [混合更新测试](?file=internal%2Fcore%2Fcluster_state_incremental_test.go#L137) · [默认模式变根测试](?file=internal%2Fcore%2Fcluster_state_root_incremental_test.go#L114) · [词项模式对照测试](?file=internal%2Fcore%2Fterm_partner_stats_test.go#L52)


### 四槽以内会生成哪些词对？

假设同一句中 A、B、C 分别出现在第 1、5、6 槽。A–B 的槽距为 4，会被记录。A–C 的槽距为 5，超过窗口。B–C 的槽距为 1，也会被记录。提取器要求两项来自同一句、词哈希不同且槽号不同。词对按两个词哈希的大小统一成无向键，同一词对多次出现也只保留一个键。查询侧和文档侧使用同一个四槽口径。 [普通文档词对窗口](?file=internal%2Fcore%2Fpipeline_state.go#L2449) · [精确文档词对窗口](?file=internal%2Fcore%2Fpipeline_state.go#L2503) · [查询词对窗口](?file=internal%2Fcore%2Fpipeline_state.go#L2631)

普通路径按打包句槽排序。宽位置路径先用位置池的全局下标找回原始句槽，再按真实句号和槽号重新排序。句号 70,000 和 80,000 的两个位置即使在打包字段里有相同句号，恢复后仍分别属于两句。查询词优先用显式位置表。未提供某个词的位置时，才考虑词项自身携带的句槽字段。 [精确位置恢复](?file=internal%2Fcore%2Fpipeline_state.go#L2378) · [查询位置来源](?file=internal%2Fcore%2Fpipeline_state.go#L2603) · [宽位置测试](?file=internal%2Fcore%2Fwide_position_fidelity_adversarial_test.go#L16)

### 从磁盘打开后，哪些状态要重新推导？

独立打开入口先映射只读段文件。解析器检查词对键、成员编号、时间桶行指针及引用关系所依赖的字段是否一致，然后装配已保存的词表、倒排、时间桶、主题行和宽位置旁表。最后由恢复后的键数组和文档元数据重建前缀表、来源统计及引用索引，并复用内存构建的事件切分函数。内存态词族聚合统计没有从段内载入，后续增量复用仍需要满足统计基线门槛。 [独立打开](?file=internal%2Fcore%2Fcsr_disk.go#L857) · [时间桶成员一致性](?file=internal%2Fcore%2Fcsr_disk.go#L1523) · [派生状态重建](?file=internal%2Fcore%2Fcsr_disk.go#L1683) · [增量复用门槛](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L437)

还有一个入口可以把新段挂到现有引擎。它先解析新段，解析失败时释放新映射。只有解析成功后，才释放先前的映射并安装新簇状态。原仓库的磁盘往返测试覆盖了释放过渡映射后重新写入、打开与读取的路径。 [重新挂载](?file=internal%2Fcore%2Fcsr_disk.go#L880) · [释放过渡映射后的往返测试](?file=internal%2Fcore%2Fcsr_disk_released_write_test.go#L17)


### 同一批证据为什么先排序再加总？

候选对每个查询组只保留一条匹配记录。后续累加前，先按匹配质量升序排列，相同质量再按组号排列。这样可以给等价证据固定的浮点运算次序。用 float64 手算，依次加 `10¹⁶、1、1` 会得到 `10¹⁶`，而先把两个 1 相加再加 `10¹⁶` 会得到 `10¹⁶ + 2`。源码中的排序适配器给小数组和长数组采用同一个比较规则。 [组匹配排序](?file=internal%2Fcore%2Fpipeline_state.go#L447) · [累加前的调用位置](?file=internal%2Fcore%2Fpipeline_cluster.go#L1050) · [原仓库改名对照测试](?file=internal%2Fcore%2Fstage4_rename_invariance_test.go#L116)

### 引用和共引会生成哪些邻接？

假设 A 的元数据列出 B 和 C，三者都在索引中。直接引用索引为 A、B 建立双向邻接，也为 A、C 建立双向邻接。随后两名被引者 B、C 由同一份声明成为共引同行。外部轨迹也可以只声明共同引用的证据，构建前会检查哪些证据在库中，并去掉一份声明里的重复 ID。显式声明产生的直接边或共引边，都可为主题相似度提供来源下限。 [直接引用展开](?file=internal%2Fcore%2Fpipeline_state.go#L1001) · [索引内共引](?file=internal%2Fcore%2Fpipeline_state.go#L1057) · [外部共引去重](?file=internal%2Fcore%2Fpipeline_state.go#L1080) · [来源下限](?file=internal%2Fcore%2Fpipeline_state.go#L2314)


### 一份文档列表怎样变成倒排索引？

假设输入按顺序是 `u2`、`u1`、更新后的 `u2`。构建器先按 ID 保留最后一份文档，再按字典序分配编号，因此 `u1` 是 0，更新后的 `u2` 是 1。若词 11 在两篇保留文档中分别出现 3 次和 1 次，它的倒排行就是 `[(0,3),(1,1)]`。每对数字表示文档号和文档内词频。倒排行长为 2，文档频数也为 2。词位置若已有显式映射，就复制原句槽。没有整张映射时，插入器才可能把旧式的一基坐标转成零基。 [直接构建索引](?file=internal%2Fcore%2Findex.go#L265) · [按 ID 固定编号](?file=internal%2Fcore%2Findex.go#L276) · [追加倒排与文档频数](?file=internal%2Fcore%2Findex.go#L342) · [还原旧式位置](?file=internal%2Fcore%2Findex.go#L344)

### 词项质量如何决定文档词序？

语料有 3 篇文档时，文档频数为 1 的词，质量是 `ln(8/3) ≈ 0.981`。文档频数为 2 的词，质量是 `ln(1.6) ≈ 0.470`。代码先从倒排统计各文档需要多少词项槽，再分配连续池，将哈希分发给各文档。每篇文档把质量较高的词排前，质量相同则按哈希升序。文档总质量沿该顺序累加，每个词贡献一次。 [计算平滑逆文档频率](?file=internal%2Fcore%2Findex.go#L612) · [分配文档词项切片](?file=internal%2Fcore%2Findex.go#L628) · [质量相同时比较哈希](?file=internal%2Fcore%2Findex.go#L581) · [固定顺序累加](?file=internal%2Fcore%2Findex.go#L651)

### 旧文档没有词族表时怎样恢复？

只有整张文档词族表缺失且有位置映射时才进入推断。同一个句槽里，先选非伴随词。若类型相同，选位宽更大的词，仍并列则选哈希更小的词。例如同槽有一条位宽 60 的伴随词，以及位宽 48、哈希分别为 21 和 27 的两条非伴随词，最终代表是 21。若该槽也是伴随词的最早位置，这条伴随词就归入组 21。 [词族恢复条件](?file=internal%2Fcore%2Findex.go#L656) · [选择句槽代表](?file=internal%2Fcore%2Findex.go#L691) · [选最早句槽归组](?file=internal%2Fcore%2Findex.go#L705)

### 堆倒排、增量重建和磁盘段如何接起来？

有堆映射时，词属性直接按哈希读取。使用紧凑词表时，以哈希最高 12 位确定一个桶，再二分查找完整哈希。第 `b` 个桶使用半开区间 `[ptr[b], ptr[b+1])`，第 4096 项记录整个词表的结尾。堆倒排释放后，遍历命中文档可以走 CSR 回调。 [高位前缀表](?file=internal%2Fcore%2Findex.go#L78) · [词表二分](?file=internal%2Fcore%2Findex.go#L91) · [统一遍历倒排](?file=internal%2Fcore%2Findex.go#L250)

新增 ID 全部排在旧 ID 之后且满足追加条件时，原文档编号可以保留。需要走 CSR 重建时，留下的旧文档从紧凑数组恢复，新文档走同一插入器。例如旧文档是 `[u1,u3]`，新增或更新 `[u2,u3]`，并删除 `u1`，最终的排序是 `[u2,u3]`，随后按新编号重建倒排。旧段的文档 ID 和层级标签会复制，宽句槽和高扩展位也会恢复。实际测试对照了增量与全量重建，并检查磁盘读回后的摘要。 [选择增量重建路径](?file=internal%2Fcore%2Findex.go#L403) · [复制映射区的文档 ID](?file=internal%2Fcore%2Findex.go#L509) · [恢复宽句槽](?file=internal%2Fcore%2Findex.go#L528) · [相同词的倒排结构摘要](?file=internal%2Fcore%2Findex.go#L745) · [增量与全量对照](?file=internal%2Fcore%2Fcluster_state_incremental_test.go#L137)


### 为什么有时可以保留原编号直接追加？

假设旧文档是 `[u01, u03]`，传入 `[u05, u04]`。这次只有追加且引擎没有活动叠加。旧堆数据可用、新 ID 互不重复且都排在 `u03` 之后时，调用端可选末尾追加。它先排列新增文档的下标，得到最终次序 `[u01, u03, u04, u05]`。原编号 0、1 原样保留，新文档取得 2、3。没有新增命中的词继续共享旧倒排。新增命中的词先复制倒排，再写入尾部。在新语料上统一计算词项质量与文档词序。 [选择快速路径](?file=internal%2Fcore%2Findex.go#L414) · [检查末尾追加条件](?file=internal%2Fcore%2Findex_append_fast.go#L31) · [按新增 ID 排序](?file=internal%2Fcore%2Findex_append_fast.go#L114) · [复制将写入的倒排](?file=internal%2Fcore%2Findex_append_fast.go#L152)

### 插入中间或删除以后，怎样重建文档号？

同一份旧列表中删除 `u01` 并加入 `u04`，最后是 `[u03, u04]`。从普通索引重建时，程序给文档重新编号，从原位置取得幸存文档的词列表和局部词属性，并用旧编号二分查询原倒排里的词频。它把旧编号 1 的 `u03` 配到新编号 0，从零累计 DF。直接传给重建器的删除集合会同时排除旧文档和增量文档。公共入口 `ApplyDocs` 实现先删后增，所以同 ID 同时出现时，它先从重建排除集移除重叠 ID，让新版本能进入最终索引。旧版本依然进入用于扣减簇贡献的集合。 [重新排列文档 ID](?file=internal%2Fcore%2Findex_from_index.go#L68) · [二分查文档内词频](?file=internal%2Fcore%2Findex_from_index.go#L23) · [用新编号重建倒排](?file=internal%2Fcore%2Findex_from_index.go#L119) · [允许同 ID 写回](?file=internal%2Fcore%2Fpipeline.go#L856)

如果已有活动叠加层，旧 CSR 只覆盖基座，追加回退到导出完整可见视图。混合更新回归测试使用同一个最终语料，同时比较顺序调用、一次混合调用和全量构建。断言涵盖语料摘要、簇摘要、查询结果，还核对适用混合路径中的插件同步次数。 [追加回退](?file=internal%2Fcore%2Fpipeline.go#L678) · [三条路径的回归测试](?file=internal%2Fcore%2Fapply_docs_test.go#L52) · [插件一次同步断言](?file=internal%2Fcore%2Fapply_docs_test.go#L132) · [保留叠加层的测试](?file=internal%2Fcore%2Fapply_docs_test.go#L143)

### 固定版本的边界输入会得到什么？

以下结果来自针对固定版本的独立小用例。样例直接读取各条路径写入的字段。

- 在 64 位宿主上，词频给到 `2³¹` 时，直接 `BuildIndex` 会先限制到 `2³¹−1`。末尾追加和从旧索引重建的增量写入处直接转为 `int32`，倒排记录中的结果是 `−2³¹`。扩展标志用 `0x0201` 测试时，两条重建路径把 `0x0200` 存到高位旁表，内联字段继续保存低位 `1`。直接构建的旁表保存完整的 `0x0201`。 [直接构建的词频限制](?file=internal%2Fcore%2Findex.go#L339) · [追加时的词频转换](?file=internal%2Fcore%2Findex_append_fast.go#L153) · [高扩展位分开保存](?file=internal%2Fcore%2Findex_from_index.go#L170)
- 从旧索引重建时，DF 从零计数，词质量、全局最大位宽和形态位先沿用旧值。测试删除一篇独自包含词 99 的文档，词 99 的 DF 变为 0，旧质量键仍存在。两篇文档都含有的词 11，沿用的全局位宽和形态位是 `64` 与 `3`，直接从幸存文档构建得到 `24` 与 `2`。 [复制旧质量和词属性](?file=internal%2Fcore%2Findex_from_index.go#L90) · [按新 DF 更新质量](?file=internal%2Fcore%2Findex.go#L609)
- 从一个从未物化簇状态、只有一篇文档的引擎删除该文档时，普通索引的重建器因幸存集合为空返回 `nil`。基座预先数过一次，导出回退又数一次。实测最终文档数为 `0`，`DeleteDocs` 返回 `2`。 [空语料时返回 nil](?file=internal%2Fcore%2Findex_from_index.go#L61) · [基座预先计数](?file=internal%2Fcore%2Fpipeline.go#L765) · [回退继续计数](?file=internal%2Fcore%2Fpipeline.go#L779)


### 覆盖旧文档后，哪个版本对查询可见？

假设基线中有 `u1` 和 `u2`，叠加批带两份 `u1`、一份新的 `u3`，并指定删除 `u2`。构建叠加时，首遇的 ID 决定遍历顺序，最后一份同 ID 的文档成为实际版本。遮蔽集合收下显式删除的 ID，也收下有增量版本的 ID。按 ID 读取时，程序先查增量子引擎，再查遮蔽，最后查基线。结果是读到新版 `u1`、新文档 `u3`，`u2` 不可见。导出当前可见视图时，程序先筛掉被遮蔽的基线版本，再追加去重后的增量文档。 [把增量 ID 纳入遮蔽表](?file=internal%2Fcore%2Fpipeline.go#L462) · [保留同 ID 的最新版本](?file=internal%2Fcore%2Fpipeline.go#L466) · [按 ID 选择可见版本](?file=internal%2Fcore%2Fpipeline.go#L360) · [导出叠加后的视图](?file=internal%2Fcore%2Fpipeline.go#L503) · [磁盘叠加的回归测试](?file=internal%2Fcore%2Fdelta_overlay_test.go#L11)

### 写入后的簇状态什么时候重算？

写路径有可用旧聚合时，先把旧簇状态放到 `pendingBase`，将交给它的待扣减 ID 汇入 `pendingDrops`。下一次簇物化把挂起信息转交给增量构建，随后由增量构建检查能否复用。强制全量、启用叠加、语料变空或旧基座缺聚合时，写路径清除挂起信息。查询副本共享只读索引和簇状态，清空自己的查询暂存。发布副本也共享只读 CSR，并复制会被增量更新改动的聚合数据。 [保存挂起的增量基座](?file=internal%2Fcore%2Fpipeline.go#L647) · [物化时接收挂起基座](?file=internal%2Fcore%2Fpipeline_state.go#L1509) · [构造查询副本](?file=internal%2Fcore%2Fpipeline.go#L246) · [复制发布聚合数据](?file=internal%2Fcore%2Fcluster_state_aggregates.go#L95)

### 磁盘映射关闭后，索引还能读到什么？

`.zcsr` 的词键与属性列可引用文件映射。拥有映射的引擎关闭时，会把文档 ID、层级标签、词键和四列词属性复制到 Go 堆，并停用捕获旧映射的导出与倒排回调，最后才调用卸载函数。测试先读取词 11 的文档频数和位宽，再关闭段，确认两项值和词键数量仍可读，且原映射倒排回调次数归零。 [复制映射上的词键](?file=internal%2Fcore%2Fpipeline.go#L209) · [停用映射倒排回调](?file=internal%2Fcore%2Fpipeline.go#L217) · [执行映射卸载](?file=internal%2Fcore%2Fpipeline.go#L222) · [关闭后的倒排断言](?file=internal%2Fcore%2Fengine_close_mmap_adversarial_test.go#L68)

### 两个词如何求最短同句槽距？

打包位置把句号放在高 16 位，槽号放在低 16 位。两侧列表按打包值排序后，先按句号对齐，同句才计算槽号差。左侧是 `[(2,3),(5,9)]`，右侧是 `[(1,9),(2,8),(5,10)]` 时，第 2 句的槽距是 5，第 5 句是 1，因此返回 1。没有同句记录时返回 −1，完全同槽时可以直接返回 0。超出打包宽度的原坐标可从宽位置旁表恢复，源码测试将紧凑槽距实现与朴素版本比较了 20,000 轮。 [紧凑坐标布局](?file=internal%2Fcore%2Fpipeline.go#L1647) · [按句槽双指针比较](?file=internal%2Fcore%2Fpipeline.go#L1705) · [导出时恢复宽位置](?file=internal%2Fcore%2Fpipeline.go#L563) · [随机用例与参考实现对照](?file=internal%2Fcore%2Fclosest_packed_slot_test.go#L66)

### 核心分块阅读顺序

核心阅读顺序是先读 term_blocks 再读 doc_blocks 和 block_store，然后读 csr_build_aux，最后读 delivery_decay 与 stage3_hook。 [词项分块](?file=internal%2Fcore%2Fterm_blocks.go#L95) · [文档分块](?file=internal%2Fcore%2Fdoc_blocks.go#L45) · [块存储](?file=internal%2Fcore%2Fblock_store.go#L50) · [CSR 构建辅助件](?file=internal%2Fcore%2Fcsr_build_aux.go#L59) · [交付衰减](?file=internal%2Fcore%2Fdelivery_decay.go#L19) · [Stage 3 钩子](?file=internal%2Fcore%2Fstage3_hook.go#L60)
