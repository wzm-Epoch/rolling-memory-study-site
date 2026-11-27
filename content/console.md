## 用户点「检索」后，请求从哪里发出？

打开调试页，在查询框输入 **cache miss**，工作区填 **demo**，其余保持默认。读前先猜，工作区前缀由哪个层拼入 cue？下面以默认后台路径和 CLI 回退分支走读源码。

### 从组件事件到 HTTP

1. 查询框使用 `v-model="form.q"`，工作区框绑定 `form.workspace`。按钮通过 `@click` 调用 `runRecall`。`form` 来自 Vue 的 `reactive`，默认 `reader=owner`、`result_mode=full`、`crystallize=false`。 [查询框](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L57) · [工作区输入](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L69) · [按钮事件](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L81) · [默认值](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L645)
2. `runRecall` 增加请求序号，复制表单快照，清空旧结果并设置加载状态。使用共享 `request` 发出 POST，路径为 `/admin/plugin/rolling-memory/recall/query`，请求体来自 `data: params`。 [表单快照](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L786) · [POST 调用](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L798)
3. 通用配置创建 Axios 实例，拦截器使用 Pinia 的管理账号状态补充认证，并能用自定义后台路径替换 `/admin`。本页直接导入共享请求模块。 [共享请求导入](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L521) · [Axios 实例](?file=admin%2Fweb%2Fsrc%2Futils%2Frequest.ts#L137) · [状态与路径处理](?file=admin%2Fweb%2Fsrc%2Futils%2Frequest.ts#L149) · [Pinia 状态定义](?file=admin%2Fweb%2Fsrc%2Fstores%2FadminInfo.ts#L4)

### 服务端使用的输入与返回

| 阶段 | 在此例中发生的变化 | 源码 |
| --- | --- | --- |
| Gin 路由 | 从管理路由组挂载插件路径。匹配 POST 请求后经过认证与权限中间件，再交给 handler。 | [挂载](?file=admin%2Finternal%2Frmconsole%2Froutes.go#L121) · [注册 POST](?file=admin%2Finternal%2Frmconsole%2Froutes.go#L158) |
| JSON 绑定 | JSON 键 `q` 进入 Go 的 `Query`，`workspace` 进入 `Workspace`。处理器确定 scope、reader 和模式，并解析本地库路径和二进制。 | [请求类型](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L149) · [处理器](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L1711) |
| 访问数据与执行检索 | 用本地库路径查询筛选项。空查询走单独的响应路径。非空查询尝试 daemon；若无法走 daemon，则构造 CLI 参数，`--q` 对应 `[demo] cache miss`，默认附 `--no-crystallize`。 | [分支入口](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L1784) · [优先尝试 daemon](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L1816) · [CLI 参数](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L1363) |
| 回到浏览器 | 后端组装 `RecallQueryResponse` 并包在统一响应里。组件取 `res.data.data`，确认序号仍是最新后写入 `result.value`，并令 `hasResult` 为 true。 | [响应结构](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L1853) · [响应出口](?file=admin%2Finternal%2Frmconsole%2Fmemory.go#L2117) · [前端接收](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L807) |

### 手算两个响应

假设 A 请求序号是 1，B 是 2。B 后发先回，组件接收并显示 B。A 延迟返回时，`1 !== 2` 为 true，第 807 行立即退出。进入 `finally` 后，序号检查同样避免 A 改变 B 的加载标志。 [旧响应保护](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L807) · [失败与清理](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L825)

Vue 模板追踪被读取的响应式状态。结果和 `hasResult` 更新后，依赖这些值的视图可以重新渲染，例如只有 `hasResult` 且当前标签为命中时才显示命中区。Python 局部变量也能保存最新结果，普通赋值本身不会通知页面框架。 [条件渲染](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L258)

Vue Router 负责页面导航。Element Plus 处理输入和按钮。Pinia 提供跨组件账号状态。Vite 的环境变量在请求配置中给出 API 基址。本章走读固定版本的真实接口及分支，示例值和两个响应的先后顺序是手工推演。 [Vue Router](?file=admin%2Fweb%2Fsrc%2Frouter%2Findex.ts#L11) · [Element Plus 按钮](?file=admin%2Fweb%2Fsrc%2Fviews%2Fadmin%2Fplugin%2Frolling-memory%2Frecall.vue#L81) · [Vite API 基址](?file=admin%2Fweb%2Fsrc%2Futils%2Frequest.ts#L38)
