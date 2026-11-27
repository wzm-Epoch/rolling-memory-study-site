import type { CourseId } from './courses'

export const exercises: Record<CourseId, {
  prompt: string; options: string[]; correct: number; explanation: string; lines: number[]; path?: string
}> = {
  cli: {
    prompt: '输入 rmem --version 后，cli.Main 收到的参数和进程退出码是什么？',
    options: ['["rmem", "--version"]，退出码 0', '["--version"]，退出码 0', '["--version"]，退出码 2'],
    correct: 1,
    explanation: '入口的 os.Args[1:] 去掉了第一项，版本分支在标准输出写入版本后返回 0。',
    lines: [15],
  },
  anchor: {
    prompt: '输入 [] timeout 与 [   ] timeout 时，分别在哪一行返回空字符串？',
    options: ['第 24 行，第 24 行', '第 26 行，第 24 行', '第 24 行，第 26 行'],
    correct: 2,
    explanation: '空括号不满足 1 至 64 字符的条件。含三个空格的括号匹配成功，再由 TrimSpace 得到空串。',
    lines: [24, 26],
  },
  import: {
    prompt: '在同一个临时库里原样重导完全相同的两段文本，收据中的 messages 和 inserted 是多少？',
    options: ['messages=0，inserted=0', 'messages=2，inserted=0', 'messages=2，inserted=2'],
    correct: 1,
    explanation: '两段内容仍经处理。文档 ID 已存在，未增加新增文档计数。',
    path: 'internal/memory/facade/import_canonical_test.go',
    lines: [81],
  },
  recall: {
    prompt: '在最小请求中加上 caps.raw=65，会出现哪一种结果？',
    options: ['顶层 JSON-RPC error', 'result.isError=true，跳过 Memory.Recall', 'result.isError=false，并返回 absent=true'],
    correct: 1,
    explanation: 'params 的形状和工具名合法。失败发生在 recallRequest。工具层把错误写到 result.isError。',
    lines: [856],
  },
  algorithm: {
    prompt: '同 ID 的两个节点分处两个条带，ToProbe 保留哪段摘要？',
    options: ['第一次遇到的节点摘要', '最后一次遇到的节点摘要', '两个节点的摘要'],
    correct: 0,
    explanation: '先访问的 ID 被写入 seen，后来出现的同 ID 节点会 continue。',
    lines: [73],
  },
  database: {
    prompt: 'Go 更新单元时，仅按 unit_id 清理旧词项。哪个显式索引支持这一查找？',
    options: ['按 (term_hash, unit_id) 的复合主键', 'rm_terms_unit_idx', '管理端的 idx_admin_logs_created_at'],
    correct: 1,
    explanation: 'rm_terms_unit_idx 的索引键就是 unit_id。查询条件只绑定了这一列。',
    lines: [46],
  },
  console: {
    prompt: 'A 的序号是 1，B 是 2，B 已显示。之后 A 返回，旧响应会怎样？',
    options: ['覆盖显示的 B', '被直接忽略，保留 B 的结果', '把 B 的加载状态改回 true'],
    correct: 1,
    explanation: '第 807 行比较序号。旧响应不会更新 result，finally 同样只允许最新请求修改加载状态。',
    lines: [807],
  },
  engineering: {
    prompt: '打开已有 JSONFileStore 时，反向映射 subToParent 从哪里重建？',
    options: ['父记录的 SubUnitIDs', '子单元的独立正文行', 'ROLLING_MEMORY_DB 环境变量'],
    correct: 0,
    explanation: '打开文件后遍历已反序列化的父记录，把每个子 ID 指回其父 ID。',
    path: 'sdk/go/local/store.go',
    lines: [84],
  },
}
