## 为什么词项表已有主键，还需要另一个索引？

沿 `facade.New` 找到 `store.Open`，后者把配置中的 `DB` 路径和存储配置交给 `db.Connect`。本章先对照本地 SQLite 的读写，再读管理端的一对迁移。 [门面打开库](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L89) · [传入配置路径](?file=internal%2Fstore%2Fstore.go#L46) · [本地 SQLite 入口](?file=internal%2Fdb%2Fdb.go#L98)

### 一条记录涉及哪些表？

- `rm_docs` 以 `unit_id` 标识文档，保存时间、层级、词项计数与文档字段。文件导入路径使用来源指针等元数据，并从原文件解析文本。 [文档表](?file=internal%2Fcore%2Fstore.go#L22) · [文件路径的持久化调用](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1098)
- `rm_terms` 用 `(term_hash, unit_id)` 作复合主键。一个文档可以有多个词项，一个词项也可以出现在许多文档中。相同的词项和单元组合只允许一行。 [词项倒排表](?file=internal%2Fcore%2Fstore.go#L36)
- `rm_unit_meta` 用同一类 `unit_id` 保存 `ref_pointer`、身份字段、`locus` 等业务信息。想核对路径来源时，从这张表继续追来源索引。 [业务元数据表](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L26)

更新一个单元时，写库函数先准备文档写入，再以 `DELETE FROM rm_terms WHERE unit_id = ?` 清理这个单元的旧词项，随后写入新词项。复合主键的首列是 `term_hash`。按单元删除只绑定 `unit_id`，所以模式另建 `rm_terms_unit_idx`。 [实际写入函数](?file=internal%2Fcore%2Fstore.go#L371) · [按单元清理](?file=internal%2Fcore%2Fstore.go#L379) · [按单元索引](?file=internal%2Fcore%2Fstore.go#L46)

### 一次性 SQLite 实验

`scripts/sqlite_lab.py` 从本地目录读取固定提交的 `SQLiteSchema`，在内存库里建表。实验插入文档 `u1`、`u2`，以及 `(10,u1)`、`(20,u1)`、`(20,u2)` 三个词项行。比较保留与临时移除单列索引时的查询计划，再执行和 Go 写库路径相同的参数化删除。

| 观察 | 实验结果 |
| --- | --- |
| 有 `rm_terms_unit_idx` | `WHERE unit_id=?` 的计划使用该索引查找 |
| 在实验库里移除索引 | 同一查找变为扫描 |
| 删除 `u1` 的旧词项并写入 `(30,u1)` | 更新后剩下 `(20,u2)` 和 `(30,u1)`，`u2` 未受影响 |

实验用等价的 SELECT 查看索引选择，再验证真实 DELETE 的表状态。SQLite 会按版本和统计信息调整计划，`EXPLAIN QUERY PLAN` 适合诊断。 [SQLite 官方文档](https://www.sqlite.org/eqp.html)

### 管理端第 4 个迁移

管理端迁移命令将 `migrations/*.sql` 内嵌，再把 `__PREFIX__` 替换为配置表前缀。该命令的连接串明确使用 PostgreSQL 写库配置。第 4 个 up 在管理日志表按 `created_at DESC, id DESC` 建索引。down 删除同名索引。对照上下两个脚本，可以确认被撤销的对象是索引本身。这里做的是源码核对。 [内嵌文件](?file=admin%2Fcmd%2Fmigrate%2Fmigrate.go#L17) · [前缀替换](?file=admin%2Fcmd%2Fmigrate%2Fmigrate.go#L51) · [迁移连接串](?file=admin%2Fcmd%2Fmigrate%2Fmigrate.go#L64) · [建立索引](?file=admin%2Fcmd%2Fmigrate%2Fmigrations%2F000004_admin_logs_index.up.sql#L5) · [撤销索引](?file=admin%2Fcmd%2Fmigrate%2Fmigrations%2F000004_admin_logs_index.down.sql#L1)

本地内存实验验证的是 Go 核心的 SQLite 模式。管理端的 PostgreSQL 迁移与运行时可能使用的管理端 SQLite 部署路径应分别追踪。


### 同一条写入在哪个事务结束？

来源认证和来源记录可以先提交。规范文档写入随后另开事务，把核心文档、词项、引用、业务元数据和替换计数放在一起。调用方拥有最终提交点。可对照[来源事务提交](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1095)、[事务外准备](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L503)、[规范事务提交](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L648)。

[运行过的核心事务测试](?file=internal%2Fcore%2Fstore_ingest_tx_test.go#L74)在同一个事务内写入文档、词项和业务探针，回滚后分别确认三张表均无记录。另一个测试[重复使用同一文档 ID](?file=internal%2Fcore%2Fstore_ingest_tx_test.go#L101)并提交，最终只保留最新文本与最新词项。


### 队列任务何时算应用完成？

[准备阶段](?file=internal%2Fmemory%2Flocalvault%2Fclient.go#L287)生成待写文档。进入[队列提交事务](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L656)后，先比对当前状态、尝试号、租约令牌与清理代次，再写规范数据。只有[队列终态更新](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L706)也匹配并成功，文档与任务状态才一起提交。测试在终态更新时触发 SQL 错误，此时文档、词项、元数据均无残留，原任务仍为 running。[终态失败测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L890) · [旧代次和失效租约测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L928)


### 正好到期的一刻，哪种操作成功？

相对于领取时刻记为第 0 秒，最初租期为 60 秒。第 10 秒申请续 20 秒时，拟到期是第 30 秒，[续租取两者中较晚的到期点](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L303)，所以仍是第 60 秒。第 30 秒续 120 秒才将到期延长至第 150 秒。

[续租](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L313)要求旧到期时间严格大于当前时间。[重新领取](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L225)接受到期时间小于或等于当前时间。因此第 150 秒原租约不能续租，任务可以重新领取并更换凭据。[续租边界测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L225)

[延迟重试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L340)会把任务放回 pending，并写明下次可领时间。其他可运行任务仍可被领取。[三种终态](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L605)都检查任务归属。applied 另核对清理代次并记录修订序号，failed 留下错误文本，canceled 清理租约后结束。[终态与修订序号测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L367)


### 已入队、已应用、已可见分别怎么判断？

带预算的入队先累加输入切片中的载荷字节，再在写事务内检查 pending 与 running 的实际总量。相同请求键会读回原行，逐项核对事件时间、身份和载荷。假设现有一项 pending、载荷为 5 字节，限额也是 5 字节。同键同内容重试只返回原行，新键新增 5 字节会触发事务回滚。批内相同键重复出现时，输入预检仍对每一项计字节。 [入队预检](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L122) · [事务内预算](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L165) · [五字节测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L509)

若一项 pending 和一项 running 各有 5 字节，入队预算看到 10 字节，而统计中的 `PendingBytes` 为 5 字节。另一方面，统计的 `AppliedID` 是仍留在表中的 applied 队列行 ID 最大值，`VisibleThroughSeq` 则使用修订序号。 [状态统计](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L493) · [状态与字节量测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L480)

设基线构建水位为 120，快照文件已就绪且清理代次一致。当前修订为 123、基线后有 3 条变更时，可见水位是 123。当前修订为 2170、基线后有 2050 条变更时，超过 2048 条上限，可见水位退回 120。若快照未就绪或基线代次不一致，水位为 0。统计只把应用修订序号为正且在水位内的 applied 行计入 `VisibleApplied`。 [水位推导](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L468) · [差量上限](?file=internal%2Fmemory%2Flocalvault%2Fcore_engine_csr.go#L20) · [差量超限测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L797)

当应用修订序号被**构建水位**覆盖后，applied 行才满足清理条件。canceled 清理看代次，须早于当前代次。待领、运行中及失败的行继续保留。 [清理语句](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L576) · [覆盖前后测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L537) · [取消代次测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L825)


### 怎样验证批量入队是原子的？

一组测试把同一个结果追到三个不同的位置。成功提交后关闭再打开 SQLite，仍能查到两行，并按请求键读出第二条的原始字节。把第二个请求键写成纯空白时，批次在预处理阶段拒绝，队列表仍为空。另一组有效输入则会走到写事务，测试触发器让第二次 INSERT 报错，最终行数也是零，说明第一条写入随事务撤销。 [预处理与写入](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L102) · [重开验证](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L79) · [触发器验证](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L113)

同键同内容的两次重复输入可以产生两个返回位置，两个位置引用同一个队列 ID，表里只有一行。随后把一个新键和一个同键异载荷请求合成一批。测试要求冲突可用 `errors.Is` 识别，表中行数仍为一，排在冲突项前面尝试插入的新请求也被撤销。 [幂等断言](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L141) · [冲突断言](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L153)


### 两套连接同时领取一条任务会发生什么？

测试对同一个 SQLite 文件打开两套独立句柄，每套允许一个连接。它用通道同时放行两个 goroutine，并让双方传入同一个固定时间和一分钟租期。测试要求双方都不报错，且恰好一方领到任务。成功方读到的状态是 running，尝试号为 1。测试没有规定哪一方获胜。 [双连接与通道](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L164) · [唯一领取者断言](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L206)

在使用 `BEGIN IMMEDIATE` 的连接配置下，领取把候选读取和带状态条件的更新放在同一个写事务内。另一方进入时，在同一请求时刻看到的 running 行仍未到期。空队列返回“没有领到、无错误”。零时刻、零租期、纳秒加法越界和关闭连接则会报错，测试逐一检查了这些区别。 [领取事务](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L183) · [条件更新](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue.go#L241) · [异常边界测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L424)


### 旧队列怎样获得延迟重试能力？

测试先手工建一张没有 `next_attempt_at_ns` 的旧表，并装上两项历史索引。当前版本打开该库时会尝试加列，随后确认队列索引。测试检查 pending 索引仍为全量索引、新 running 索引存在且旧 claim 索引移除，最后通过正常入口完成入队、领取、安排延迟重试。 [旧表夹具](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L614) · [加列与索引入口](?file=internal%2Fmemory%2Flocalvault%2Fcanonical_store.go#L431) · [索引断言](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L661) · [迁移后的业务操作](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L683)

另一个测试在已有队列上两次调用打开方法，每次都检查 `PRAGMA schema_version` 与初始值相同，以发现重复建删索引造成的模式版本变化。可见性测试则可以暂时替换文件就绪探针，结束时还原，并用真实的队列应用方法创建已应用记录。 [重复打开测试](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L699) · [发布状态夹具](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L723) · [已应用记录夹具](?file=internal%2Fmemory%2Flocalvault%2Fingest_queue_test.go#L730)


### SQLite 怎样把三张表还原成可检索索引？

`LoadIndex` 在同一个事务快照读取文档、引用和词项。文档按 `unit_id` 排序，从 0 开始分配内部编号。引用按来源和序号追加到各文档的元数据。词项按哈希和文档排序，相同哈希的行连续出现。遇到下一个哈希时，加载器把上一组切成一条倒排行，并用行长作为文档频数。最后一组在循环结束后单独收尾。 [索引加载入口](?file=internal%2Fcore%2Fstore.go#L453) · [分配内部文档号](?file=internal%2Fcore%2Fstore.go#L488) · [收束连续倒排行](?file=internal%2Fcore%2Fstore.go#L579) · [收尾最后一个词](?file=internal%2Fcore%2Fstore.go#L647)

假设词 11 在 `u1` 出现 3 次，在 `u2` 出现 1 次。两行生成倒排 `[(0,3),(1,1)]`，括号里分别是文档号和该词在文档内的频次。词 11 的文档频数为 2。若全库只有这两篇文档，质量公式给出 `ln(1 + (2 − 2 + 0.5)/(2 + 0.5)) = ln(1.2)`。这个值和每篇文档的词项列表都在读完后计算。Vault 全量构建会用恢复的索引建立引擎，并从引擎生成簇状态。 [追加词频记录](?file=internal%2Fcore%2Fstore.go#L589) · [根据文档频数计算质量](?file=internal%2Fcore%2Findex.go#L608) · [Vault 全量构建](?file=internal%2Fmemory%2Flocalvault%2Fcore_bridge_enabled.go#L269)

### 位置 BLOB 怎样拆回句号和槽号？

每个位置依次写一个句号和一个槽号，两者都是 Go 的有符号变长整数。位置 `(0,1)` 和 `(2,70)` 编码成十六进制字节 `00 02 04 8C 01`。读取器按两次 varint 解码得到一对坐标，并把结果追加到共享位置池。若最后一项缺少槽号，就恢复本次调用前的池长度。成功返回的子切片容量等于长度，因此对某一词的位置子切片做追加时，会得到新的存储空间。 [位置编码](?file=internal%2Fcore%2Fstore.go#L84) · [位置流解码](?file=internal%2Fcore%2Fstore.go#L108) · [限制子切片容量](?file=internal%2Fcore%2Fstore.go#L130)

### 为什么引用改用序号，高位标志又怎样保真？

同一文档声明 `["ev_1", "ev_1", "no_1", ""]` 时，以 `(unit_id, ord)` 为主键可以保留每个位置，读回顺序与写入一致。旧表迁移通过四条依次执行的 SQL 保留现有记录，测试核对主键、旧记录顺序及重复目标可插入。这个测试覆盖成功迁移，源码在这四条语句外没有显式事务。 [引用表主键](?file=internal%2Fcore%2Fstore.go#L47) · [旧表迁移步骤](?file=internal%2Fcore%2Fstore.go#L70) · [引用原样往返断言](?file=internal%2Fcore%2Fstore_citation_fidelity_adversarial_test.go#L45) · [重复目标插入检查](?file=internal%2Fcore%2Fstore_citation_fidelity_adversarial_test.go#L107)

词项的 `class_flags` 用最低字节存词形，第二字节保存角色和低三位扩展标志，第 16 至 31 位保存完整的 `ExtFlags`。例如完整标志 `0x0201` 含第 9 位，加载时会在词项旁表里保留整份 `0x0201`。仅含低三位的词仍可从角色字节恢复。两组回归测试还分别比较了 SQLite 读回与直接建索引的语料摘要。 [打包持久化位](?file=internal%2Fcore%2Fstore.go#L324) · [恢复完整扩展标志](?file=internal%2Fcore%2Fstore.go#L627) · [高位往返断言](?file=internal%2Fcore%2Fstore_extflags_persist_fidelity_adversarial_test.go#L42) · [摘要相等断言](?file=internal%2Fcore%2Fstore_extflags_persist_fidelity_adversarial_test.go#L39)


### 一个磁盘簇段怎样写到最终路径？

先用各数组的项数和元素宽度推导载荷；需要时把区段尾部补到八字节边界。以三篇文档的文档行指针为例，包含结尾边界共四项，每项四字节，已经占满十六字节。若有两篇文档，三项原先占十二字节，写盘时仍为该区段预留十六字节。随后的词项、词对、时间桶、主题行和元数据都按固定顺序写入。 [布局计算](?file=internal%2Fcore%2Fcsr_disk.go#L96) · [区段宽度表](?file=internal%2Fcore%2Fcsr_disk.go#L137) · [数组写入起点](?file=internal%2Fcore%2Fcsr_disk.go#L569)

写入器为头部字段和整个载荷分别计算 CRC32C，读取时可核对段字节的完整性。语料摘要描述有效索引内容。普通堆倒排已释放、摘要尚未计算时，写入器可以用紧凑数组补算倒排贡献，使磁盘端恢复后能够再次核对。最后在目标目录创建临时文件，写入后同步并关闭，再重命名到最终路径。 [段体校验与语料摘要](?file=internal%2Fcore%2Fcsr_disk.go#L791) · [校验值写入](?file=internal%2Fcore%2Fcsr_disk.go#L824) · [文件发布顺序](?file=internal%2Fcore%2Fcsr_disk.go#L828) · [释放过渡映射后的往返测试](?file=internal%2Fcore%2Fcsr_disk_released_write_test.go#L17)


### 一个磁盘簇段怎样读回内存？

读取器依次核对魔数、版本和类型，再检查头部 CRC32C。它比较声明的段体长度与文件长度，检查段体 CRC32C，随后验证各项计数的表示范围，并按写入端的布局重新推导段体长度。有已有索引时，还会检查段与索引的文档数和语料摘要。验证后的长数组可以在小端且起始地址八字节对齐的机器上直接引用段体。读取定长结构时还检查本机结构宽度，条件不满足就逐字段解码。 [段读取入口](?file=internal%2Fcore%2Fcsr_disk.go#L923) · [复算载荷布局](?file=internal%2Fcore%2Fcsr_disk.go#L968) · [判断能否直接映射](?file=internal%2Fcore%2Fcsr_disk.go#L1048)

例如文档行指针为 `[0, 2, 5]`，词项池须有 5 条记录。文档 0 使用下标 0 和 1，文档 1 使用下标 2、3 和 4。若倒排记录给出文档号 1、行内词项编号 1，平面下标就是 `2 + 1 = 3`。首尾正确仍可能出现内部边界倒退，所以读取器在解码后还逐行检查区间，并检查每一条倒排引用落在对应文档的词项行内。 [逐文档检查行边界](?file=internal%2Fcore%2Fcsr_disk.go#L1464) · [检查倒排引用](?file=internal%2Fcore%2Fcsr_disk.go#L1487)

### 宽行号、引用和宽句槽放在哪里？

定长元数据的标签长度高位记录附加区是否存在。单篇文档的尾区先放标签，再按标志读取宽行号、引用 ID 和词项扩展标志。引用条数按剩余字节约束，外部语料 ID 也可以原样保留。文档 ID 和标签可直接引用映射区，引用 ID 则转为独立字符串。若首文档声明全局宽位置旁表，读取器在已读元数据的最远末端找到该表，按位置池下标恢复真实句号与槽号。宽行号描述文档在来源中的行范围，宽句槽描述词项在文档中的出现位置。 [拆解长度高位](?file=internal%2Fcore%2Fcsr_disk.go#L1307) · [恢复完整行号](?file=internal%2Fcore%2Fcsr_disk.go#L1344) · [保存引用字符串](?file=internal%2Fcore%2Fcsr_disk.go#L1376) · [还原宽位置旁表](?file=internal%2Fcore%2Fcsr_disk.go#L1441)

### 语料摘要为什么在读回之后再核对一次？

段头的语料摘要可在挂载前与现有索引核对。读取后，代码用恢复的倒排行、文档词项和位置重新得到倒排摘要，再用解析后的索引核对非零的段头语料摘要。以 64 位宿主为例，行号 7 与 `2³² + 7` 的低 32 位相同，存在宽行号时会追加完整端点作为哈希输入。引用和高位词项标志也只在语料确实包含它们时扩展输入，从而保留原有常见语料的摘要口径。 [语料摘要入口](?file=internal%2Fcore%2Fcsr_disk.go#L192) · [宽行号摘要编码](?file=internal%2Fcore%2Fcsr_disk.go#L248) · [从 CSR 复算倒排摘要](?file=internal%2Fcore%2Fcsr_disk.go#L319) · [核对读回的语料摘要](?file=internal%2Fcore%2Fcsr_disk.go#L1585)

## 召回读取的是哪个语料快照？

### 只读入口、规范段与构建权限

`loadCorpusSnapshot` 先检查外部数据库变更。前台关闭构建时，只尝试已发布快照，取不到就返回空快照。允许构建时，命中进程缓存还需已验证世代等于当前写入世代、有上次确认时间、事件编码键相同，以及快照有至少 2,048 个文档或已标记为陈旧。缓存未通过这组条件时，调用 `buildCorpusSnapshot`，并通过 `context.WithoutCancel` 保留上下文值，让构建脱离原请求的取消。 [读取快照逐行讲解](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2236)

构建入口先检查清空世代，再取得构建互斥锁并记录写入起始世代。它优先装配规范存储的磁盘簇段及有界增量。成功后登记快照与确认时间，验证位置最多推进到本次构建看到的世代。比如开始时看到世代 7，构建期间写入世代变成 8，此次登记不能把世代 8 标成已验证。规范路径不可用时，只读入口可返回缓存或空结果，允许构建的调用才进入下面的表扫描。 [构建入口逐行讲解](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2289)

后续检索还要给快照绑定核心引擎。`ensureSnapshotCoreEngine` 在锁内先尝试复用，随后用规范语料指纹匹配磁盘 CSR。磁盘段不可用且关闭构建时返回无引擎，允许构建时才调用一次构建并持久化。 [引擎装配逐行讲解](?file=internal%2Fmemory%2Flocalvault%2Fcore_bridge_enabled.go#L135)

### 构建回退怎样判断缓存有效？

先读取数据库的 `docs_rev` 与 `bg_rev`。两个修订号和事件编码键都匹配时，再核对 `episodic_rev`，全部通过就直接复用快照。快速核对未通过时，采集文档数量、行号和正文长度等指纹。若背景修订号未变，可以直接复用该部分指纹。只要修订行可读，随后用聚合指纹核对缓存时仍要求修订号匹配。这样同长度文本替换也不会被聚合值掩盖。 [修订号快路径](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2344) · [聚合指纹](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2375) · [二次缓存核对](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2412)

### 真正重建时读取哪三类记录？

1. **内联正文**从 `rm_units` 查询，跳过 `@ref:` 占位。槽缓存按文档 ID 查找，且要求正文仍相同、词项计数已存在。至少 64 条未缓存时，按区间交给 2 至 12 个独立词项提取器并行处理。全部完成后再写回缓存并装配内联条目。 [内联扫描与校验](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2448) · [并行提取与写回](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2508)
2. **背景块**读取 `rm_bg_chunks`。文件键优先用相对路径，缺省时用绝对路径。代码据此生成文件哈希，再以「文件键加锚」或单元 ID 生成块哈希，并解析来源行范围。至少 128 条时并行转换，之后仍按扫描切片顺序装配条目。 [背景块扫描](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2580) · [位置和哈希](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2608)
3. **事件索引**在事件编码键非空时读取。行数和最大行号统计覆盖整个事件索引表，因为修订号也覆盖所有编码代。随后从行号 0 起装配事件条目，读取失败会返回错误。 [事件指纹与加载](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2682)

最后拼合三类切片，建立已验证事件 ID 集和「文档 ID → 切片下标」的映射，把指纹、修订号与文档同时记录在快照中。有缓存时，在写锁下更新快照、确认时间和已验证世代。 [汇总与缓存发布](?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2701)
