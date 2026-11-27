## 两行 JSONL 会写成什么？

先读 [导入并召回的测试](?file=internal%2Fmemory%2Ffacade%2Fmemory_test.go#L174)。它在临时目录准备本地数据库与 JSONL 文件，导入一轮对话，再问「老张搬到哪里了？」。预测一下，数据库里是两段原文，还是能联系回原文件的记录？

### 最小输入

每行是一个 JSON 对象。下面保留解释这条路径所需的字段。输入是合成对话。

```json
{"type":"user","sessionId":"cm1","timestamp":"2026-03-02T08:00:00Z","message":{"role":"user","content":"老张搬到了上海。"}}
{"type":"assistant","sessionId":"cm1","timestamp":"2026-03-02T08:01:00Z","message":{"role":"assistant","stop_reason":"end_turn","content":[{"type":"text","text":"记住了。"}]}}
```

### 从文件到可检索单元

| 阶段 | 这条输入怎样变化 | 源码 |
| --- | --- | --- |
| 文件与参数 | 调用方传入文件路径、scope `mem:test`、收据中的 session `transcript`、audience `shared` 和 `replay=false`。文件内部的 `sessionId` 仍是 `cm1`。 | [测试入口](?file=internal%2Fmemory%2Ffacade%2Fmemory_test.go#L182) |
| 解析与轮次 | `ImportFile` 检查 audience、scope 和扩展名。导入尝试冻结解析视图，按轮读取段。需要完成证据才保存这一轮。 | [ImportFile](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L510) · [读取冻结视图](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L644) · [跳过未完成轮](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L609) |
| 角色与内容 | 一段用户消息渲染为 `[user] 老张搬到了上海。`，助手段也带上自己的角色。过长的段会在这里切分。具体规范切分委托给 `episodic.Chunk`。 | [SegmentUnits](?file=internal%2Fepisodicunit%2Fepisodicunit.go#L81) |
| 标识与来源 | `unit.DocID` 是 `ep_` 加上 SHA-256 十六进制文本的前 24 个字符，输入是 scope、一个空字节、渲染后的块文本。单块来源可写成 `@ref:jsonl:<路径>:0#0`，末尾两项分别是轮次与段索引。 | [DocID](?file=internal%2Fepisodicunit%2Fepisodicunit.go#L60) · [轮次指针](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L614) · [段与块指针](?file=internal%2Fepisodicunit%2Fepisodicunit.go#L94) |
| 来源与索引 | 先写来源记录、索引负载和完整性数据，随后写入用于检索的文档、词项与元数据。文件导入传入空身份，可由指针回查原文。 | [来源索引](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1081) · [记录来源与提交](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1092) · [写入标准检索记录](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1098) |
| 召回 | 调用 `Recall`，断言 `Bands` 非空，且 `RawHits` 至少一条文本含「上海」。最后另查 `Recent`，确认新记录已可见。 | [测试断言](?file=internal%2Fmemory%2Ffacade%2Fmemory_test.go#L185) |

### 手工推演重试

同一个 scope 和同一段渲染文本再次导入，产生相同的文档 ID。保存成功后仍增加 `messages`。只有写入前在 `rm_docs` 查不到该 ID 时，才增加 `inserted`。独立的收据测试用另一组两段合成文本，验证初次插入 2 个单元，原样重导 `messages=2`、`inserted=0`，文档数仍为 2。收据的 `offset` 和 `total_lines` 按物理行数计。 [判断已有文档](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L623) · [收据字段](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L678) · [重导断言](?file=internal%2Fmemory%2Ffacade%2Fimport_canonical_test.go#L76)

导入在上游实现中逐个单元推进。来源快照末尾发现文件变更会返回错误和重试提示，已写入的单元会留存。跟踪其他失败场景时应逐个核对提交点。 [快照变更分支](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L655)

### 做一次反向查找

从 `RawHits` 中包含「上海」的测试断言往回找。记录哪个结构持有原始文字、哪个字段持有定位原文的指针、哪个键用于识别重复文档。 [查看命中断言](?file=internal%2Fmemory%2Ffacade%2Fmemory_test.go#L194) · [查看 Unit 字段](?file=internal%2Fepisodicunit%2Fepisodicunit.go#L35)

### 三种边界可以直接读行注

- [压缩来源测试](?file=internal%2Fmemory%2Ffacade%2Fimport_snapshot_test.go#L21)用 zstd 压缩同一对消息，核对解压后的行计数和压缩来源指针。
- [源文件变化测试](?file=internal%2Fmemory%2Ffacade%2Fimport_snapshot_test.go#L62)在导入途中追加未完成轮。第一次导入报告变化，原有 120 个单元保留，重试时跳过一个未完成尾部。
- [损坏来源测试](?file=internal%2Fmemory%2Ffacade%2Fimport_snapshot_test.go#L113)截断压缩数据，断言返回错误且测试库没有文档。

对照[规范导入的快照判断](?file=internal%2Fmemory%2Ffacade%2Fmemory.go#L655)与[金库的来源提交及规范写入](?file=internal%2Fmemory%2Flocalvault%2Fepisodic_index.go#L1095)，可以看到两种提交边界。快照变更检查发生在各单元处理之后。单元写入中，来源事务的提交也发生在规范写入调用之前。
