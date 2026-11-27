
<script setup lang="ts">
import { computed, ref } from 'vue'
import { fileHref } from './data'

const mcp = 'internal/mcp/mcp.go'
const facade = 'internal/memory/facade/memory.go'
const vault = 'internal/memory/facade/local_vault.go'
const result = 'internal/memory/recall/result.go'
type Step = { title: string; detail: string; path: string; line: number; error?: boolean }
const step = (title: string, detail: string, path: string, line: number, error = false): Step =>
  ({ title, detail, path, line, error })

const cases = {
  empty: {
    title: '空库，正常返回',
    calls: [
      step('tools/call', '将 params 交给 toolCall。', mcp, 728),
      step('toolCall', '确认 params 为对象，name 为 recall。', mcp, 736),
      step('recallRequest', '参数转换成功，写入 Presence 后继续。', mcp, 855),
      step('Memory.Recall', '通过 scope 检查，进入 localVaultRecall。', facade, 184),
      step('localVaultRecall', '候选、条带和缺口均为空，Absent 为 true。', vault, 1475),
      step('ToProbe → 工具结果', '得到精简对象与缩进文本，isError 为 false。', mcp, 864),
    ],
    values: [
      step('JSON-RPC 请求', 'cue = zzzqqqxxx · mode = probe', 'internal/mcp/mcp_test.go', 366),
      step('RecallRequest', 'RawLimit = 10 · Offset = 0 · DeliveryWindow = auto', mcp, 839),
      step('查询正文', 'query = zzzqqqxxx', vault, 734),
      step('Result', 'Bands = [] · RawHits = [] · Absent = true（无降级、无缺口）', vault, 1475),
      step('探针对象', 'hits = [] · absent = true', result, 113),
      step('工具响应', 'content[0].text 是 JSON 字符串，structuredContent 是对象。', mcp, 767),
    ],
  },
  cap: {
    title: 'raw = 65',
    calls: [
      step('tools/call', '工具声明仍对应 recall。', mcp, 728),
      step('recallRequest', '超过上限 64，返回错误。', mcp, 812, true),
      step('recallResponse', '在调用 Memory.Recall 以前返回。', mcp, 856, true),
      step('toolError', '封装错误文本及 isError。', mcp, 783, true),
    ],
    values: [
      step('参数 map', 'cue = zzzqqqxxx · mode = probe · caps.raw = 65', 'internal/mcp/recall_budget_test.go', 20),
      step('参数转换结果', '零值 RecallRequest 与非空 error。', mcp, 813, true),
      step('工具响应', 'result.isError = true · content 为错误文本。', mcp, 785, true),
    ],
  },
  params: {
    title: 'params 改为数组',
    calls: [
      step('tools/call', '仍进入工具分发。', mcp, 728),
      step('toolCall', 'params 的 map 类型断言失败。', mcp, 737, true),
      step('errorResponse', '立即返回 JSON-RPC 参数错误。', mcp, 925, true),
    ],
    values: [
      step('原始 params', '[]', mcp, 729),
      step('协议响应', '顶层 error.code = -32602 · message = params must be an object', mcp, 739, true),
    ],
  },
}
const current = ref<keyof typeof cases>('empty')
const scenario = computed(() => cases[current.value])
</script>

<template>
  <section class="trace" aria-labelledby="trace-title">
    <h2 id="trace-title">跟踪同一个请求</h2>
    <div class="trace-controls" role="group" aria-label="选择请求场景">
      <button v-for="(item, key) in cases" :key="key" type="button" :aria-pressed="current === key" @click="current = key">{{ item.title }}</button>
    </div>
    <div class="trace-columns">
      <figure v-for="diagram in [{ label: '函数调用图', steps: scenario.calls }, { label: '数据变化图', steps: scenario.values }]" :key="diagram.label">
        <figcaption>{{ diagram.label }}</figcaption>
        <ol>
          <li v-for="entry in diagram.steps" :key="entry.title" :class="{ 'trace-error': entry.error }">
            <a :href="fileHref(entry.path, entry.line)">{{ entry.title }} <small>L{{ entry.line }}</small></a>
            <p>{{ entry.detail }}</p>
          </li>
        </ol>
      </figure>
    </div>
  </section>
</template>
