## 看到一个测试或配置项，怎样找到实际消费者？

这一章从三个入口练习反查。先看 SDK 测试如何在重启后恢复映射，再追一个配置项，最后辨认宿主、构建与研究代码各自何时运行。

### SDK：从测试追踪一次重新打开

测试把 JSON 文件放进 `t.TempDir()`，用合成数据保存父记录 `docA`，再登记 `sub0 → docA`。调用 `Flush()` 后新建一个存储对象，并断言查 `sub0` 能解析到父记录和原文。最后删除子单元的映射，断言没有独立文档被删除。 [测试准备](?file=sdk%2Fgo%2Flocal%2Fstore_persistence_test.go#L13) · [重新打开](?file=sdk%2Fgo%2Flocal%2Fstore_persistence_test.go#L27) · [清理断言](?file=sdk%2Fgo%2Flocal%2Fstore_persistence_test.go#L39)

| 动作 | 更新的状态 | 实现 |
| --- | --- | --- |
| 保存父记录 | `docs["docA"]` 持有正文和附属字段 | [保存记录](?file=sdk%2Fgo%2Flocal%2Fstore.go#L130) |
| 建父子映射 | 更新内存中的 `subToParent`，在已有父记录的 `SubUnitIDs` 中保留子项 | [保存映射](?file=sdk%2Fgo%2Flocal%2Fstore.go#L94) |
| 刷盘，再创建对象 | 持久化记录。读取端反序列化 `docs`，根据父记录中的子项重建反向索引 | [Flush](?file=sdk%2Fgo%2Flocal%2Fstore.go#L177) · [读取和恢复](?file=sdk%2Fgo%2Flocal%2Fstore.go#L68) |
| 解析子 ID | 查 `subToParent`。没有映射时返回输入 ID | [查映射](?file=sdk%2Fgo%2Flocal%2Fstore.go#L119) |

试着预测删掉 `Flush()` 后的新对象从哪里恢复子项。测试中的路径初始为空，写入 API 先改变内存，重开要从磁盘读。

### 配置：为什么命令选中了这个库？

对 `ROLLING_MEMORY_DB` 反查配置加载器。实际优先级是非空的显式 DB 选项、环境变量、TOML 的 `[core].db`、默认路径。假设显式选项给出 `a.db`，环境变量是 `b.db`，配置文件是 `c.db`，`a.db` 胜出。打开存储时，`store.Open` 把解析后的 `cfg.DB` 交给 SQLite 连接函数。 [DB 优先级](?file=internal%2Fconfig%2Fconfig.go#L354) · [实际消费者](?file=internal%2Fstore%2Fstore.go#L46)

### 找到每段代码的执行时机

- **主程序运行**。rmem 交给 CLI 分发，业务运行时才调用配置和数据库。 [CLI 入口](?file=cmd%2Frmem%2Fmain.go#L15)
- **宿主事件**。示例 hook 配置在宿主的 `UserPromptSubmit` 注册命令，调用插件目录中的包装器。部署该配置后，事件由宿主触发。 [事件及命令](?file=hooks%2Fhooks.json#L3)
- **编译与安装**。`//go:embed` 编译时把技能文本纳入二进制。Windows 安装脚本确定安装目录，生成 `rmem.cmd`，写入 `install.json`，并按条件更新用户 PATH。这些行为由安装脚本触发。 [嵌入指令](?file=skill_resources.go#L9) · [安装路径](?file=install.ps1#L48) · [别名、安装记录与 PATH](?file=install.ps1#L234)
- **评测和研究**。CLI 中有独立的评测命令分支。R 侧的运行封装逐个给命令参数加引号后启动子进程，读取输出，并将非零退出状态转换为 R 错误。`rm_json` 在调用时附加 `--json`。 [CLI 分发](?file=internal%2Fcli%2Fdispatch.go#L196) · [R 子进程](?file=research%2Fr%2Frmemory.R#L50) · [请求 JSON](?file=research%2Fr%2Frmemory.R#L66)

这些学习例子使用临时文件或手工推演。安装脚本和宿主 hook 在本章作为源码阅读。
