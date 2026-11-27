## 参数是怎样走进 Go 的？

给终端输入 **rmem --version**。先想一下，Go 程序会从哪取到 `--version`，版本号会写到哪里，终端又怎样知道命令成功？

### 跟踪最小输入

1. 进程收到类似 `["rmem", "--version"]` 的参数数组，第一项也可能是可执行文件路径。
2. [入口第 15 行](?file=cmd%2Frmem%2Fmain.go#L15)用 `os.Args[1:]` 取参数切片。此时 `cli.Main` 看到的是 `["--version"]`。
3. [cli.Main](?file=internal%2Fcli%2Fdispatch.go#L33)接收这个切片及三个标准流。`stdin` 是 `io.Reader`，`stdout` 和 `stderr` 是 `io.Writer`。
4. 解析后，版本分支写入标准输出并返回整数 0。外层的 `os.Exit(0)` 把成功状态交给操作系统。

### 手工推演

在固定版本下，`rmem --version` 的标准输出是 `rolling-memory 0.0.12` 加换行，退出码为 0。参数用法错误则写标准错误并返回 2。整数退出码是另一个观察结果，由操作系统或父进程读取。

### 对照上游断言

[TestVersionHelpAndUsageErrors](?file=internal%2Fcli%2Fcli_test.go#L472)断言版本输出、帮助文本和用法错误的退出码。测试帮助函数把内存缓冲区传给 `Main`，可以分别比较标准输出和标准错误。本章对照固定版本代码和断言推演示例。
