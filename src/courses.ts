import MarkdownIt from 'markdown-it'
import cliLesson from '../content/cli.md?raw'
import anchorLesson from '../content/anchor.md?raw'
import importLesson from '../content/import.md?raw'
import recallLesson from '../content/recall.md?raw'
import algorithmLesson from '../content/algorithm.md?raw'
import databaseLesson from '../content/database.md?raw'

import consoleLesson from '../content/console.md?raw'
import engineeringLesson from '../content/engineering.md?raw'

const markdown = new MarkdownIt({ html: false })
export const published = [
  { key: "cli", title: "从命令行入口开始", brief: "从 C 的 argc / argv 对照 Go 的参数、标准流与退出码。", icon: "›_", source: {"path":"cmd/rmem/main.go","line":15}, html: markdown.render(cliLesson) },
  { key: "anchor", title: "查询开头的工作区锚", brief: "跟踪正则捕获、nil 分支与条带稳定排序。", icon: "[ ]", source: {"path":"internal/memory/recall/locus_scope.go","line":22}, html: markdown.render(anchorLesson) },
  { key: "import", title: "一段记录如何进入本地库", brief: "从导入测试追踪 JSONL、内容标识与来源指针。", icon: "{}", source: {"path":"internal/memory/facade/memory_test.go","line":174}, html: markdown.render(importLesson) },
  { key: "recall", title: "一次 recall 如何得到回答", brief: "跟踪 MCP 请求、空结果与出错分支。", icon: "⌕", source: {"path":"internal/mcp/mcp.go","line":854}, html: markdown.render(recallLesson) },
  { key: "algorithm", title: "用数据结构读检索算法", brief: "从候选筛选追到探针中的顺序与去重。", icon: "∈", source: {"path":"internal/memory/recall/result.go","line":67}, html: markdown.render(algorithmLesson) },
  { key: "database", title: "用数据库解释持久化", brief: "反查 Go 读写、SQLite 查询计划与管理端迁移。", icon: "▤", source: {"path":"internal/core/store.go","line":22}, html: markdown.render(databaseLesson) },
  { key: 'console', title: '从页面追到后端', brief: '跟踪管理端的表单、HTTP、Go 处理器和界面更新。', icon: '▥', source: { path: 'admin/web/src/views/admin/plugin/rolling-memory/recall.vue', line: 786 }, html: markdown.render(consoleLesson) },
  { key: 'engineering', title: '扩展到完整工程', brief: '从测试和配置反查 SDK、安装、宿主和研究脚本。', icon: '↻', source: { path: 'sdk/go/local/store_persistence_test.go', line: 13 }, html: markdown.render(engineeringLesson) },
] as const

export type CourseId = typeof published[number]['key']
