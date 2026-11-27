# Rolling-Memory 中文源码学习站

[在线学习站](https://wzm-epoch.github.io/rolling-memory-study-site/) · [进度与验收](./进度与验收.md)

学习站包含 8 章课程、1,683 个可检索的固定版本文件、60 个完整讲解文件及 11 个有明确讲解范围的文件，累计 25,119 个有注解的非空行。教材版本为 `0.0.12`，提交为 `bc450ab285aa5017ebba1fcda5403303b516d751`。[固定版本源码](https://github.com/rocareer/rolling-memory/tree/bc450ab285aa5017ebba1fcda5403303b516d751)

## 本地启动

首次使用此仓库时，先运行 npm ci 和 npm run build 生成 dist。GitHub Pages 从 docs 目录发布已构建的站点。

Windows 已安装 Python 3 时，双击 **启动学习站.cmd**。浏览器会打开本机地址 [http://127.0.0.1:8765/](http://127.0.0.1:8765/)。阅读完成后关闭启动窗口，或按 Ctrl+C。

也可在本目录运行 `python scripts/serve.py --open`。若端口占用，运行 `python scripts/serve.py --port 8766 --open`。服务器仅绑定本机地址。课程、图、检索、语法高亮和源码快照都随 `dist` 提供。

## 阅读与复现

- 核心阅读顺序是先读 term_blocks 再读 doc_blocks 和 block_store，然后读 csr_build_aux，最后读 delivery_decay 与 stage3_hook。 [词项分块](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fterm_blocks.go#L95) · [文档分块](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fdoc_blocks.go#L45) · [块存储](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fblock_store.go#L50) · [CSR 构建辅助件](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fcsr_build_aux.go#L59) · [交付衰减](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fdelivery_decay.go#L19) · [Stage 3 钩子](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fstage3_hook.go#L60)
- 从首页打开「跟踪一次 recall」，阅读[核心代码导读](https://wzm-epoch.github.io/rolling-memory-study-site/?view=course&chapter=recall)。导读串起导入、倒排索引、召回请求、增量合并与结果交付，并提供管理端、SDK 等模块的功能速览。
- 在同一课的交互图中切换空库、预算越界和参数形状错误。点击具体节点可跳到对应源码行。
- recall 课程可继续阅读候选合并、来源核验、条带排序和完整结果渲染。数据库章补充了发布快照、缓存复用和构建回退。 [语料快照课程](https://wzm-epoch.github.io/rolling-memory-study-site/?view=course&chapter=database)
- 本轮可读 `localVaultRecall` 的余下分支与 `buildCorpusSnapshot` 的构建回退，逐行覆盖候选条带、引用补齐、快照指纹与缓存锁。 [本地召回源码](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fmemory%2Ffacade%2Flocal_vault.go#L702) · [快照构建源码](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fmemory%2Flocalvault%2Fvault.go#L2289)
- 搜索「退出码」或 `locusAnchor`，可以组合语言、作用、技术、模块及讲解状态。选择「部分讲解」可直接查看已审核的行范围。精读页可选择行号、复制行链接和保存书签。
- [unit_relations.go 五问关系](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Funit_relations.go#L1) 已完整讲解：全文件 1,519 行、1,435 个非空行，本次新增编写 907–1519 共 586 行，并原样归档 160–405 共 234 行。启动学习站后可在浏览器打开该链接。
- 本批九份课程覆盖 2,376 个非空行，建议先读 [sparse_vec.go](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fsparse_vec.go#L13)，再读 [endorse_parallel.go](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fendorse_parallel.go#L1) 及其回归测试。启动学习站后可在浏览器打开这些链接。
- 本批四份课程覆盖 894 个非空行，建议先读 [delivery_groups.go 的交付分组](https://wzm-epoch.github.io/rolling-memory-study-site/?file=internal%2Fcore%2Fdelivery_groups.go#L188)，再读 external_citations.go 的派生视图与 episodic_component_test.go 的事件组件回归。启动学习站后可在浏览器打开该链接。
- 运行 `python scripts/sqlite_lab.py`，在一次性内存库中复现课程里的查询计划和词项变化。对应课程为「用数据库解释持久化」。
- [进度与验收](./进度与验收.md)记录交付范围、逐行讲解覆盖和 Go 测试命令。已有运行输出随离线版存放在 `验收证据`。

## 从开发目录重建

在包含 `package.json`、`content` 和 `src` 的工作区中执行。准备 Python 3.10+、Git 和受 Vite 支持的 Node.js。将示例路径换成固定提交的本地工作树。

```powershell
npm.cmd ci
npm.cmd run catalog -- 'D:\固定提交工作树'
npm.cmd run typecheck
npm.cmd run build
npm.cmd run verify
python scripts/sqlite_lab.py
python scripts/serve.py --open
```

源码生成器核对固定提交后读取 Git 对象，校验脚本对原始字节与行注范围复算。各组件的许可证在站点页脚。

## 源码与许可

固定版本源码保留原有版权声明与第三方许可，本站用于非商业学习。参见 [上游许可证](./UPSTREAM-LICENSE.txt) 与 [上游声明](./UPSTREAM-NOTICE.txt)。

在线版将 9 个上游文件里的数据库连接示例替换为占位文字。文件详情保留上游原文入口。课程和行注来自固定版本。
