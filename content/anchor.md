## 方括号里的工作区名去了哪里？

给函数一个合成查询 **[ demo ] timeout**。先预测它会取到哪段字符，哪些字符会留给检索正文。

### 依次跟踪三步

1. [编译模式](?file=internal%2Fmemory%2Frecall%2Flocus_scope.go#L18)匹配查询的开头方括号段。
2. [读取捕获组](?file=internal%2Fmemory%2Frecall%2Flocus_scope.go#L22)。下标 1 对应 `" demo "`，两侧各有一个空格。
3. [返回工作区名](?file=internal%2Fmemory%2Frecall%2Flocus_scope.go#L26)。`TrimSpace` 得到 `"demo"`。`StripLocusAnchor` 可以把同一条输入变成 `"timeout"`。

### 手算两条空结果

`[] timeout` 不符合 1 至 64 字符的捕获条件，第 24 行返回空串。`[   ] timeout` 可以完成匹配，第 26 行裁掉捕获内容的所有空白，结果也是空串。先判断走到哪一行，再比较返回值。

### 手算交付顺序

假设三个条带 A、B、C 各有一个节点，工作区分别为 `other`、` DEMO `、`demo`。对 `[demo] timeout`，由[第 49 行](?file=internal%2Fmemory%2Frecall%2Flocus_scope.go#L49)将 B、C 分类为命中。结果变为 **B、C、A**，B 和 C 的相对顺序保留。所有条带都命中时，分区函数提前返回。

### 对照上游案例

[本地检索测试](?file=internal%2Fmemory%2Ffacade%2Flocal_recall_test.go#L453)展示按工作区锚调整优先级的场景。上面的三个条带是单独构造的手算例子。
