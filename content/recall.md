## 核心代码导读

用「导入一轮对话，再用一句话找回原文」贯穿固定版本。

1. **导入并保留来源。** `ImportFile` 从 JSONL 读取已完成的对话轮次，`SegmentUnits` 给角色文本分块。`DocID` 由 scope 和块文本计算，重导时可识别同一单元。来源指针记录原文件位置。来源和索引负载先提交，随后写入标准检索记录。 [导入入口](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L510) · [标识与分块](?file=internal%2Fepisodicunit%2Fepisodicunit.go#L60) · [提交顺序](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1081)
2. **建立倒排索引。** `BuildIndex` 对重复的 `UnitID` 保留输入中的最后一份文档，按 ID 排序编号，再建立词项到文档的倒排表。查询时按索引状态和评分设置进入簇管线或基础路径。基础路径沿查询词的倒排条目累积候选权重。 [建索引](?file=internal%2Fcore%2Findex.go#L265) · [查询分流与倒排扫描](?file=internal%2Fcore%2Fpipeline.go#L959)
3. **把请求交给检索内核。** MCP 将参数转为 `RecallRequest`，`Memory.Recall` 检查 scope。普通检索剥离 cue 首部的工作区锚并扩大候选池，为读取原文和组装结果留出余量。本地传输加载语料快照，通过适配层调用内核。 [MCP 入口](?file=internal%2Fmcp%2Fmcp.go#L854) · [检查 scope](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L184) · [准备查询](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L729) · [快照到内核](?file=internal%2Fmemory%2Flocalvault%2Fcore_engine_csr.go#L227)
4. **合并基线与增量。** `SearchWithPositions` 在存在增量时分别查基线与增量。遮蔽集合排除已删除或被替换的旧版本。合并按 `UnitID` 去重，再按能量降序、同分按 ID 升序排列，最后截取 `topK`。例如基线有 B(8)，增量有 B(5)，归并时 B 使用新版本的 5 分。 [增量分流](?file=internal%2Fcore%2Fpipeline.go#L940) · [合并逻辑](?file=internal%2Fcore%2Fpipeline.go#L1795)
5. **交付可引用的结果。** 客户端按命中 ID 读原文，并记录不可用的来源。普通本地检索在候选和条带均为空、未降级、来源无缺口且无已诊断的索引缺口时，才标记 `Absent`。结果组装后应用工作区锚和交付上限。MCP 的 `probe` 走精简投影，`full` 走正文渲染与常规结构投影。 [原文读取](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L430) · [缺失判定与交付上限](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1471) · [输出投影](?file=internal%2Fmcp%2Fmcp.go#L864)

详细例子可接着读[记录导入](?view=course&chapter=import)、[数据结构与评分](?view=course&chapter=algorithm)和[持久化](?view=course&chapter=database)。

### 其他模块速览

- **CLI 与宿主集成**负责分发 `rmem` 子命令、接收宿主事件，并提供插件配置和安装入口。 [命令行](?view=course&chapter=cli) · [宿主与安装](?view=course&chapter=engineering)
- **管理后端、Web 与迁移**分别处理管理接口、界面交互和管理库表结构升级。 [管理端](?view=course&chapter=console) · [数据库](?view=course&chapter=database)
- **Go 配套代码**负责配置加载、更新检查和状态查询。算法课还可查阅索引维护、关系计算与交付分组的已有讲解。 [工程导读](?view=course&chapter=engineering) · [算法](?view=course&chapter=algorithm)
- **SDK、测试与研究**分别提供 Go 调用接口、回归断言与研究脚本。仓库共用目录还收录构建配置、文档、许可证和测试向量。 [工程导读](?view=course&chapter=engineering)

## 给 recall 一份最小请求，会收到哪种结果？

这里使用合成请求，假设测试库是新建空库。先预测 `mode: "probe"` 的 `content[0].text`、`structuredContent` 和 `isError` 会是什么。

```json
{"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"recall","arguments":{"cue":"zzzqqqxxx","mode":"probe"}}}
```

### 从接口到本地检索

1. `tools/list` 返回声明，`tools/call` 把 `params` 交给 `toolCall`。运行时检查 `params` 是对象、名称是 `recall`，随后取得 `Memory` 并解析调用的位置信息。 [工具声明](?file=internal%2Fmcp%2Ftools.go#L24) · [分发入口](?file=internal%2Fmcp%2Fmcp.go#L726) · [工具调用](?file=internal%2Fmcp%2Fmcp.go#L736)
2. `recallRequest` 从动态 map 构造 `facade.RecallRequest`。这个例子的 `Cue` 为 `zzzqqqxxx`，`Mode` 为 `probe`，`RawLimit` 为 10，`Offset` 为 0，`DeliveryWindow` 为 `auto`。转换成功后，`recallResponse` 设置 `Presence` 并调用 `memory.Recall(request)`。 [参数转换](?file=internal%2Fmcp%2Fmcp.go#L795) · [响应入口](?file=internal%2Fmcp%2Fmcp.go#L854)
3. `Memory.Recall` 检查配置和 scope，再进入本地实现。普通检索剥去 cue 首部的工作区锚，在本例中查询字符串保持 `zzzqqqxxx`。近况模式会走另外一条路径。 [Recall](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L184) · [recent 分支](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L713) · [处理 cue](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L734) · [召回调用](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L778)
4. 底层返回 `*Result`，包含 `Bands`、`RawHits`、`Gaps`、`Absent` 和 `Meta`。普通本地检索在候选与条带均为空、检索未降级、来源可用且索引无缺口时才置 `Absent=true`。 [结果结构](?file=internal%2Fmemory%2Frecall%2Fresult.go#L39) · [缺失判定](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1475)

### 预测输出，再对照测试

`probe` 分支用 `ToProbe` 得到带有 `hits` 的精简对象，额外将它缩进为 JSON 字符串。上述空库请求得到 `absent=true` 和空 `hits`，工具成功返回 `isError=false`。上游测试同时断言了空库结果和缩进 JSON 的形状。 [probe 投影](?file=internal%2Fmcp%2Fmcp.go#L864) · [probe 字段](?file=internal%2Fmemory%2Frecall%2Fresult.go#L113) · [探针断言](?file=internal%2Fmcp%2Fmcp_test.go#L417)

`full` 分支先计算渲染字符预算，再分别生成文本与常规结构。工具包裹层总是创建 `content`。普通调用、金标 scope 或 `probe` 才附 `structuredContent`，所以常驻服务的常规 `full` 调用可以省去重复结构。 [full 投影](?file=internal%2Fmcp%2Fmcp.go#L873) · [工具结果包裹](?file=internal%2Fmcp%2Fmcp.go#L767)

| 改动 | 最早返回点 | 外部可见结果 |
| --- | --- | --- |
| `params` 改为数组 | [检查 params 形状](?file=internal%2Fmcp%2Fmcp.go#L737) | JSON-RPC 顶层 `error`，代码 `-32602` |
| 加 `"caps":{"raw":65}` | [检查 raw 上限](?file=internal%2Fmcp%2Fmcp.go#L812) | 转换失败，跳过 `Memory.Recall`，工具返回 `result.isError=true` |
| `Memory.Recall` 返回错误 | [检查服务错误](?file=internal%2Fmcp%2Fmcp.go#L861) | 工具返回 `result.isError=true` 和经处理的错误文本 |
| 正常执行，空库无命中 | [形成 absent 状态](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1480) | 工具返回 `result.isError=false`，探针中的 `absent=true` |

边界测试覆盖 `raw=0`、1、64、负数和 65。0 走默认值 10，65 在请求转换阶段失败。注意测试的直接被测函数是 `recallRequest`，工具包裹层的形状需继续追到 `toolCall`。 [预算断言](?file=internal%2Fmcp%2Frecall_budget_test.go#L8) · [工具错误包裹](?file=internal%2Fmcp%2Fmcp.go#L783)

## 候选怎样变成有来源的条带？

### 客户端先加载原文，再合并候选

内置传输 `QueryBlindManifold` 先校验 scope，加载语料快照，在检索前后都检查上下文。它把正能量的内核命中映射为 `QueryHit`。有快照条目时取层级、时间和地址，缺少条目时仍保留 ID、分数与事件层缺省值。此时结果中还没有原文。 [传输层逐行讲解](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L1054)

`RecallWithOptions` 按 ID 读取原文，再合并 SDK 的第二路排名。内置本地模式取至少 20 条 SDK 候选，并按 SDK 分数相对首项的比例 `s` 重算权重，公式是 `maxRankedWeight × (1+s) × (1+0.368s)`。仅初始通道命中的单元把现有权重乘以 0.65。自定义传输最多取 6 条本地候选。已有传输结果时，只补入至多 2 条可读的仅本地候选，并要求分数达到 SDK 首项的 75%。最后按分数降序、ID 升序排列。本地模式使用可读候选配额，遇到来源缺口时保留诊断标记。 [SDK 补入条件](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L500) · [合并排序](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L570) · [可读候选配额](?file=internal%2Fmemory%2Flocalvault%2Flocal_candidates.go#L6)

### 补入被引用的原始证据

本地召回先把 Noetic 命中从原始证据流剥离。随后最多检查排序靠前的 3 条正分回忆，以 `maxW × MatchScore × coverage` 计算补入分。已经出现的单元、空 ID 和 Noetic ID 都跳过。候选池低于 `2 × topK` 时，系统尝试加载缺席的引用单元。读取失败时留下缺口，读到非空正文时才带入来源与作者。候选整体再按分数排列，并把命中工作区锚的候选稳定前移。 [引用补入](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L802) · [工作区锚排序](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L864)

### 同一轮的多个命中怎样拼接？

命中若带对话指针，就按单元 ID 验证原文和实际指针。原指针及实际指针都应能拆出段号，实际来源必须处于原轮次，结果也必须是真正文。比如轮次 A 的索引指针读回 A 的另一段可以参与组装。读回轮次 B、空文本或 `@ref:` 占位时，记录来源缺口并跳过。后续用验证过的正文回填字段。长消息的后续块没有角色标签时，通过同轮同段的来源找回角色。每个轮次只建一个分组，分数最高的命中作为代表，其他合法命中仍保留为组内证据。 [来源核验与分组逐行讲解](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L905)

轮次组按命中段号整理正文，只拼接已验证的命中。若最早命中段号大于 0，则尝试通过验证入口补首段。随后按查询聚焦内容窗口，输出 `episodic_turn_band` 和一条对应的 `RawHits` 记录。独立命中则走 `cell_band`，优先采用精炼文本，批量查文件坐标，标题依次尝试位置、工作区和内部地址。两条路径的原文记录都设置 `in_band=true`，以便正文避免重复打印。 [轮次条带](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L984) · [独立条带](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1092)

### 条带何时入选，召回何时写回？

同一会话里，若最新候选的分数乘以 e 后达到会话最高分，它会提升至该最高分。排序依次看工作区锚、分数、同会话时间和原入队序。交付循环遵守 `topK`，自适应窗口还可能在首条之后按 `峰值参考 / e` 提前停止，匹配锚的候选可越过这一阈值。仍有条带名额时，再拟加入已有的 Noetic 回忆。所有引用都被标成来源不可用的回忆会跳过。 [会话重排](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1194) · [条带入选](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1235) · [回忆条带](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1253)

写回另有门槛。预热、`probe`、`NoCrystallize` 和评测 scope 会跳过新回忆的构造。合格时，系统先从可用证据中收集至多 4 个去重单元，以证据集生成 trace key，再按条件附加既有回忆引用。只读快照模式跳过本地保存，普通模式按语料规模选择同步保存或异步提交。检索降级写入诊断，结果缺失判定随后检查候选、条带和缺口。已有回忆的激活发生在交付裁剪之后，还受只读和评测条件约束。 [回忆构造与保存](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1313) · [诊断](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1393) · [裁剪与激活](?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L1471)

## full 的正文和结构回执怎样保持一致？

`renderRecall` 先生成带 scope、当前时间、条带数、原始命中数和缺口类别数的外层标签，再按条带类型生成正文。已标 `in_band` 的原始命中只在条带里展示。正文中的已知缺口按固定顺序列出，`Absent` 和上游裁剪状态分别生成提示。 [渲染入口](?file=internal%2Fmemory%2Frecall%2Fresult.go#L140) · [原文去重](?file=internal%2Fmemory%2Frecall%2Fresult.go#L186) · [缺口与既有裁剪](?file=internal%2Fmemory%2Frecall%2Fresult.go#L222)

渲染器按 Unicode rune 计预算。它先减去起止标签和换行，再为截断标记预留空间。截取正文前缀后，若前缀里已有可用的换行，就优先回退到该行末。极小预算下，代码仍保留标签，正文溢出时也可能保留独立提示。真正发生渲染层截断时，`Meta.truncated.chars` 同步设为真。MCP 先调用 `Render`，再调用 `ToDict`，因此结构化回执能带出这次截断。 [截断与回执逐行讲解](?file=internal%2Fmemory%2Frecall%2Fresult.go#L250) · [MCP 返回顺序](?file=internal%2Fmcp%2Fmcp.go#L873) · [回执测试](?file=internal%2Fmemory%2Frecall%2Fresult_test.go#L14)
