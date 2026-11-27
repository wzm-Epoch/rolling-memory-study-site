<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { published } from './courses'
import CourseTrace from './CourseTrace.vue'
import { exercises } from './exercises'
import { copy, highlight, splitLines } from './reader'
import { fileHref, moduleIndex, read, root, sourceName } from './data'
import type { Lesson, Manifest, ReadingPosition, RecordItem } from './types'

const introFiles = { cli: published[0].source, anchor: published[1].source }
const manifest = ref<Manifest>()
const current = ref(new URL(location.href))
const activeFile = ref<RecordItem>()
const lesson = ref<Lesson>()
const raw = ref('')
const indexData = ref<RecordItem[]>([])
const busy = ref(true)
const fault = ref('')
const statusMessage = ref('')
const answer = ref<number>()
const treeOpen = ref(false)
const moreOpen = ref(false)
const filesPerPage = 30
const linesPerPage = 120
const shown = ref(filesPerPage)
const sourcePage = ref(0)
const reading = ref<ReadingPosition>()
const saved = ref<ReadingPosition[]>([])
const color = ref<'light' | 'dark'>('light')
let loadCounter = 0
let announcement: ReturnType<typeof setTimeout> | undefined

function stored<T>(key: string, fallback: T): T {
  try { return JSON.parse(localStorage.getItem('rm-reader-' + key) || 'null') ?? fallback }
  catch { return fallback }
}

function store<T>(key: string, value: T) {
  try { localStorage.setItem('rm-reader-' + key, JSON.stringify(value)) } catch { /* private mode */ }
}

reading.value = stored('reading', undefined)
saved.value = stored('saved', [])
color.value = stored('theme', matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
watch(color, value => {
  document.documentElement.dataset.theme = value
  store('theme', value)
}, { immediate: true })

const query = computed(() => current.value.searchParams)
const requestedFile = computed(() => query.value.get('file') || '')
const view = computed(() => requestedFile.value ? 'reader' : query.value.get('view') || 'home')
const course = computed(() => published.find(chapter => chapter.key === query.value.get('chapter')) || published[0])
const chapterNumber = computed(() => published.findIndex(chapter => chapter.key === course.value.key) + 1)
const exercise = computed(() => exercises[course.value.key])
const line = computed(() => {
  const number = Number(/^#L([1-9]\d*)$/.exec(current.value.hash)?.[1] || 1)
  return number <= (activeFile.value?.lines ?? Number.MAX_SAFE_INTEGER) ? number : 1
})
const sourceLines = computed(() => splitLines(raw.value))
const windowLines = computed(() => {
  const start = sourcePage.value * linesPerPage
  const language = activeFile.value?.language || ''
  const sections = activeFile.value?.sections || []
  return sourceLines.value.slice(start, start + linesPerPage).map((text, i) => {
    const number = i + start + 1
    const segment = language === 'Vue' ? sections.findLast(section => section.line < number)?.language : undefined
    return { number, text, html: highlight(text, segment || language) }
  })
})
const notesByLine = computed(() => {
  const map = new Map<number, Lesson['notes'][number]>()
  for (const note of lesson.value?.notes || []) {
    for (let number = note.start; number <= note.end; number++) map.set(number, note)
  }
  return map
})
const lineNote = computed(() => notesByLine.value.get(line.value))
const noteText = computed(() => lineNote.value?.body ||
  (sourceLines.value[line.value - 1]?.trim() ? '此行的中文讲解待核对。' : '空行，用于分隔相邻代码。'))
const isSaved = computed(() => saved.value.some(item => item.path === requestedFile.value && item.line === line.value))
const fileName = computed(() => requestedFile.value.split('/').at(-1) || '')
const siblingFiles = computed(() => {
  const folder = requestedFile.value.slice(0, requestedFile.value.lastIndexOf('/') + 1)
  return (manifest.value?.routes || []).filter(item => item.path.startsWith(folder) && !item.path.slice(folder.length).includes('/'))
})
const totalNotes = computed(() => manifest.value?.shards.reduce((sum, shard) => sum + shard.covered, 0) || 0)

const filters = computed(() => ({
  q: query.value.get('q') || '', lang: query.value.get('lang') || '', role: query.value.get('role') || '',
  tech: query.value.get('tech') || '', module: query.value.get('module') || '', status: query.value.get('status') || '',
}))
type Filter = keyof typeof filters.value
const menuOptions = computed(() => {
  const sorted = (list: string[]) => Array.from(new Set(list)).sort((a, b) => a.localeCompare(b, 'zh-CN'))
  return [
    { key: 'lang', label: '语言', values: sorted(indexData.value.map(file => file.language)) },
    { key: 'role', label: '作用', values: sorted(indexData.value.map(file => file.role)) },
    { key: 'tech', label: '技术', values: sorted(indexData.value.flatMap(file => file.evidence.map(e => e.tag))) },
    { key: 'module', label: '模块', values: sorted(indexData.value.map(file => file.module)) },
    { key: 'status', label: '讲解状态', values: sorted(indexData.value.map(file => file.status)) },
  ] as const
})
const results = computed(() => {
  const { q, lang, role, tech, module, status } = filters.value
  const terms = q.toLowerCase().trim().split(/\s+/).filter(Boolean)
  return indexData.value.flatMap(file => {
    if ((lang && file.language !== lang && !file.sections.some(s => s.language === lang) && !(lang === 'SQL' && file.evidence.some(e => e.tag === 'Go + SQL'))) ||
        (role && file.role !== role) || (module && file.module !== module) || (status && file.status !== status) ||
        (tech && !file.evidence.some(e => e.tag === tech))) return []
    const hits = file.symbols.filter(symbol => terms.some(term => symbol.name.toLowerCase().includes(term)))
    const sources = [file.path, file.summary, file.role, file.module, ...file.symbols.map(item => item.name)]
    if (!terms.every(term => sources.some(text => text.toLowerCase().includes(term)))) return []
    const symbol = hits.find(item => terms.includes(item.name.toLowerCase())) || hits[0]
    const evidence = file.evidence.find(item => item.tag === tech)
    const openLine = file.path === introFiles.anchor.path && terms.includes('locusanchor') ? 22 : symbol?.line || evidence?.line || file.firstExplained || undefined
    const reason = symbol ? '符号命中：' + symbol.name : q ?
      terms.some(term => file.path.toLowerCase().includes(term)) ? '路径命中' : '职责或分类命中' :
      evidence ? evidence.tag + ' · 第 ' + evidence.line + ' 行' : file.role
    const rank = (file.covered ? 5 : 0) + (symbol ? 10 : 0)
    return [{ file, openLine, reason, rank }]
  }).sort((a, b) => b.rank - a.rank || a.file.path.localeCompare(b.file.path))
})

function navigate(url: string, replace = false) {
  if (replace) history.replaceState({}, '', url)
  else history.pushState({}, '', url)
  updateLocation()
}

function jumpToMain() {
  const main = document.getElementById('main')
  main?.setAttribute('tabindex', '-1')
  main?.focus()
}

function updateLocation() {
  const before = current.value
  current.value = new URL(location.href)
  if (before.pathname !== current.value.pathname || before.search !== current.value.search) {
    if (!(before.searchParams.get('view') === 'index' && view.value === 'index')) window.scrollTo(0, 0)
    answer.value = undefined
    treeOpen.value = false
  }
}

function internal(event: MouseEvent) {
  const anchor = (event.target as Element).closest('a')
  if (!anchor || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey ||
      event.altKey || anchor.target || anchor.hasAttribute('download')) return
  const url = new URL(anchor.href, location.href)
  if (url.origin !== location.origin || url.pathname !== location.pathname) return
  event.preventDefault()
  navigate(url.href)
}

function filter(key: Filter, value: string, replace = false) {
  const updated = new URLSearchParams(query.value)
  if (value) updated.set(key, value)
  else updated.delete(key)
  navigate('?' + updated.toString(), replace)
  shown.value = filesPerPage
}

function select(number: number) {
  if (number < 1 || number > sourceLines.value.length) return
  navigate(fileHref(requestedFile.value, number))
}

async function scrollToLine(focus = false) {
  await nextTick()
  const row = document.getElementById('L' + line.value)
  if (row) {
    if (matchMedia('(max-width: 620px)').matches) {
      row.scrollIntoView({ block: 'center', inline: 'nearest' })
    } else {
      const pane = row.closest('.source-scroll')
      if (pane) {
        const paneBox = pane.getBoundingClientRect()
        const rowBox = row.getBoundingClientRect()
        if (rowBox.top < paneBox.top || rowBox.bottom > paneBox.bottom)
          pane.scrollTop += rowBox.top - paneBox.top - pane.clientHeight / 2
      }
    }
    if (focus) row.querySelector('button')?.focus({ preventScroll: true })
  }
}

async function keyboard(event: KeyboardEvent, number: number) {
  if (event.key !== 'ArrowDown' && event.key !== 'ArrowUp') return
  event.preventDefault()
  select(number + (event.key === 'ArrowDown' ? 1 : -1))
  await scrollToLine(true)
}

function announce(message: string) {
  statusMessage.value = message
  clearTimeout(announcement)
  announcement = setTimeout(() => { statusMessage.value = '' }, 2400)
}

async function copyText(text: string, success: string) {
  try { announce(await copy(text) ? success : '浏览器未允许复制，可手动选择内容。') }
  catch { announce('浏览器未允许复制，可手动选择内容。') }
}

function locationForShare() {
  return new URL(fileHref(requestedFile.value, line.value), location.href).href
}

function bookmark() {
  const position = { path: requestedFile.value, line: line.value }
  saved.value = isSaved.value ? saved.value.filter(item => item.path !== position.path || item.line !== position.line) :
    [position, ...saved.value]
  store('saved', saved.value)
}

function upstream(file: string, lineNumber?: number) {
  return manifest.value?.base + '/' + file.split('/').map(encodeURIComponent).join('/') + (lineNumber ? '#L' + lineNumber : '')
}

function download(file: RecordItem) {
  return root + sourceName(file, file.binary ? '.bin' : '.txt')
}

async function loadView() {
  const revision = ++loadCounter
  const config = manifest.value
  if (!config) return
  fault.value = ''
  busy.value = true
  try {
    if (view.value === 'reader') {
      activeFile.value = undefined
      lesson.value = undefined
      raw.value = ''
      moreOpen.value = false
      const route = config.routes.find(file => file.path === requestedFile.value)
      if (!route) throw new Error('固定提交的索引中没有这个路径。')
      const files = await moduleIndex(config, route.module)
      if (revision !== loadCounter) return
      const record = files.find(file => file.path === route.path)
      if (!record) throw new Error('模块清单缺少该路径。')
      const [text, advice] = await Promise.all([
        record.binary ? Promise.resolve('') : read<string>(sourceName(record, '.txt'), false),
        record.covered > 0 ? read<Lesson>(sourceName(record, '.notes.json')) : Promise.resolve(undefined),
      ])
      if (revision !== loadCounter) return
      activeFile.value = record
      lesson.value = advice
      raw.value = text
      sourcePage.value = Math.floor((line.value - 1) / linesPerPage)
      if (sourceLines.value.length) remember()
    } else if (view.value === 'index') {
      const files = await Promise.all(config.shards.map(shard => moduleIndex(config, shard.module)))
      if (revision === loadCounter) indexData.value = files.flat()
    }
  } catch (error) {
    if (revision === loadCounter) fault.value = error instanceof Error ? error.message : '读取失败。'
  } finally {
    if (revision === loadCounter) {
      busy.value = false
      if (view.value === 'reader' && current.value.hash && !fault.value) void scrollToLine()
    }
  }
}

function remember() {
  reading.value = { path: requestedFile.value, line: line.value }
  store('reading', reading.value)
}

watch([view, requestedFile], () => { void loadView() })
watch(() => current.value.hash, () => {
  if (!activeFile.value || activeFile.value.path !== requestedFile.value) return
  sourcePage.value = Math.floor((line.value - 1) / linesPerPage)
  remember()
  void scrollToLine()
})

onMounted(async () => {
  addEventListener('popstate', updateLocation)
  addEventListener('hashchange', updateLocation)
  try {
    manifest.value = await read<Manifest>('manifest.json')
    await loadView()
  } catch (error) {
    fault.value = error instanceof Error ? error.message : '读取索引失败。'
    busy.value = false
  }
})
onUnmounted(() => {
  removeEventListener('popstate', updateLocation)
  removeEventListener('hashchange', updateLocation)
  clearTimeout(announcement)
})
</script>

<template>
  <div class="site" @click="internal">
    <a class="skip" href="#main" @click.stop.prevent="jumpToMain">跳到正文</a>
    <header class="topbar">
      <div class="top-inner">
        <a href="?" class="brand" aria-label="Rolling-Memory，首页">
          <span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>
          <span><strong>Rolling-Memory</strong><small>源码学习站</small></span>
        </a>
        <nav aria-label="主导航">
          <a href="?" :aria-current="view === 'home' ? 'page' : undefined">首页</a>
          <a href="?view=course" :aria-current="view === 'course' ? 'page' : undefined">学习课程</a>
          <a href="?view=index" :aria-current="['index', 'reader'].includes(view) ? 'page' : undefined">源码索引</a>
        </nav>
        <div class="top-tools">
          <span v-if="manifest" class="version"><span></span> v{{ manifest.version }}</span>
          <button class="theme-button" type="button" :aria-label="color === 'light' ? '切换深色' : '切换浅色'" @click="color = color === 'light' ? 'dark' : 'light'">{{ color === 'light' ? '◐' : '☼' }}</button>
        </div>
      </div>
    </header>

    <main v-if="view === 'home'" id="main" class="home shell">
      <section class="hero">
        <div class="hero-content">
          <p class="overline">中文源码导读 <span></span> 固定提交</p>
          <h1>读懂一行，<br>跟完一次调用<span class="accent">。</span></h1>
          <p class="hero-description">从 C 和 Python 已知的概念出发，跟踪 Rolling-Memory 的输入、分支和结果，再回到源码逐行核对。</p>
          <div class="actions">
            <a class="button primary" href="?view=course&chapter=cli">从命令行入口开始</a>
            <a class="button secondary" href="?view=course&chapter=recall">跟踪一次 recall</a>
            <a class="text-link" href="?view=index">按文件查阅</a>
          </div>
        </div>
        <div class="preview" aria-label="第 15 行源码预览">
          <div class="preview-top"><span class="preview-file">cmd/rmem/main.go</span><span class="preview-lang">Go</span></div>
          <div class="preview-code">
            <div><b>14</b><code><i class="code-kw">func</i> main() {</code></div>
            <div class="preview-active"><b>15</b><code>&nbsp;&nbsp;os.<i class="code-call">Exit</i>(cli.<i class="code-call">Main</i>(os.Args[1:], os.Stdin, os.Stdout, os.Stderr))</code></div>
            <div><b>16</b><code>}</code></div>
          </div>
          <a class="preview-note" :href="fileHref(introFiles.cli.path, 15)">
            <span>第 15 行</span>
            <p>先把实参和三个标准流交给 <code>cli.Main</code>，再把它返回的退出码交给操作系统。</p>
          </a>
        </div>
      </section>
      <p v-if="fault" role="alert" class="state">{{ fault }}</p>
      <section v-if="manifest" class="overview" aria-label="当前版本覆盖范围">
        <div><strong>{{ manifest.count.toLocaleString('zh-CN') }}</strong><span>跟踪文件已登记</span></div>
        <div><strong>{{ published.length }}</strong><span>可阅读的课程</span></div>
        <div><strong>{{ totalNotes }}</strong><span>非空行已有中文讲解</span></div>
        <a class="snapshot" :href="manifest.base.replace('/blob/', '/tree/')" target="_blank" rel="noreferrer"><span>固定版本原文</span><code>{{ manifest.commit.slice(0, 12) }}</code></a>
      </section>
      <section v-if="reading || saved.length" class="resume">
        <div v-if="reading"><span>上次阅读</span> <a :href="fileHref(reading.path, reading.line)">{{ reading.path }} · L{{ reading.line }}</a></div>
        <details v-if="saved.length"><summary>书签（{{ saved.length }}）</summary><ul><li v-for="item in saved" :key="item.path + item.line"><a :href="fileHref(item.path, item.line)">{{ item.path }} · L{{ item.line }}</a></li></ul></details>
      </section>
      <section class="home-courses">
        <div class="section-heading"><h2>学习路线</h2><p>从命令行到导入、召回和持久化。</p></div>
        <div class="course-cards">
          <a v-for="(chapter, i) in published" :key="chapter.title" class="course-card" :href="'?view=course&chapter=' + chapter.key">
            <span class="course-icon" aria-hidden="true">{{ chapter.icon }}</span>
            <div><span class="chapter-label">第 {{ i + 1 }} 章</span><h3>{{ chapter.title }}</h3><p>{{ chapter.brief }}</p></div>
          </a>
        </div>
      </section>
    </main>

    <main v-else-if="view === 'course'" id="main" class="shell course-layout">
      <aside class="course-nav">
        <a href="?" class="crumb">首页 / 学习课程</a>
        <ol aria-label="章节目录">
          <li v-for="chapter in published" :key="chapter.title">
            <a :href="'?view=course&chapter=' + chapter.key" :aria-current="course.key === chapter.key ? 'page' : undefined">{{ chapter.title }}</a>
          </li>
        </ol>
      </aside>
      <article class="course-body">
        <p class="overline">第 {{ chapterNumber }} 章</p>
        <h1>{{ course.title }}</h1>
        <a class="source-jump" :href="fileHref(course.source.path, course.source.line)">{{ course.source.path }}</a>
        <div class="prose" v-html="course.html"></div>
        <CourseTrace v-if="course.key === 'recall'" />
        <section class="exercise" aria-labelledby="exercise-title">
          <h2 id="exercise-title">动手预测</h2>
          <p>{{ exercise.prompt }}</p>
          <div class="choices">
            <button v-for="(option, i) in exercise.options" :key="option" type="button" :aria-pressed="answer === i" @click="answer = i">{{ option }}</button>
          </div>
          <div v-if="answer !== undefined" class="feedback" role="status">
            <strong>{{ answer === exercise.correct ? '答对了。' : '再核对这条分支。' }}</strong>
            <span>{{ exercise.explanation }}</span>
            <div class="line-links"><a v-for="n in exercise.lines" :key="n" :href="fileHref(exercise.path || course.source.path, n)">查看第 {{ n }} 行</a></div>
          </div>
        </section>
      </article>
    </main>

    <main v-else-if="view === 'index'" id="main" class="shell index-view">
      <div class="page-heading"><p class="overline">固定提交 · {{ manifest?.commit.slice(0, 12) }}</p><h1>源码索引</h1><p>按文件名、路径、符号或中文职责搜索。可以组合筛选条件。</p></div>
      <section class="search-panel" aria-label="搜索与筛选">
        <label for="catalog-query">搜索源码</label>
        <input id="catalog-query" :value="filters.q" placeholder="试试 locusAnchor、退出码或 recall.vue" @input="filter('q', ($event.target as HTMLInputElement).value, true)">
        <div class="filter-grid">
          <div v-for="field in menuOptions" :key="field.key">
            <label :for="'filter-' + field.key">{{ field.label }}</label>
            <select :id="'filter-' + field.key" :value="filters[field.key]" @change="filter(field.key, ($event.target as HTMLSelectElement).value)">
              <option value="">全部{{ field.label }}</option>
              <option v-for="option in field.values" :key="option">{{ option }}</option>
            </select>
          </div>
        </div>
      </section>
      <p v-if="busy" class="state" role="status">正在读取索引…</p>
      <p v-else-if="fault" class="state" role="alert">{{ fault }}</p>
      <template v-else>
        <div class="result-bar"><span aria-live="polite">找到 {{ results.length.toLocaleString('zh-CN') }} 个文件</span>
          <div><a :href="root + 'inventory.csv'" download="固定提交文件清单.csv">下载文件清单</a>
          <a v-if="Object.values(filters).some(Boolean)" href="?view=index">清空筛选</a></div>
        </div>
        <p v-if="!results.length" class="state">没有匹配文件。可以调整搜索词或筛选条件。</p>
        <ul class="results">
          <li v-for="{ file, openLine, reason } in results.slice(0, shown)" :key="file.id">
            <div class="result-main"><a :href="fileHref(file.path, openLine)"><code>{{ file.path }}</code></a><p>{{ file.summary }}</p></div>
            <div class="result-tags"><span>{{ file.language }}</span><span :class="{ complete: file.status === '已讲解' }">{{ file.status }}</span><small>{{ reason }}</small></div>
          </li>
        </ul>
        <button v-if="shown < results.length" class="button secondary load-more" type="button" @click="shown += filesPerPage">再显示 {{ Math.min(filesPerPage, results.length - shown) }} 个文件</button>
      </template>
    </main>

    <main v-else-if="view === 'reader'" id="main" class="reader-shell">
      <div class="reader-header">
        <div><a class="crumb" :href="'?view=index&module=' + encodeURIComponent(activeFile?.module || '')">源码索引<span v-if="activeFile"> / {{ activeFile.module }}</span></a>
          <h1>{{ fileName }}</h1><p class="file-path">{{ requestedFile }}</p>
        </div>
        <div v-if="activeFile" class="reader-actions">
          <button type="button" class="button secondary tree-toggle" :aria-expanded="treeOpen" @click="treeOpen = !treeOpen">文件树</button>
          <a class="button secondary" :href="upstream(activeFile.path, activeFile.binary ? undefined : line)" target="_blank" rel="noreferrer">固定版本原文</a>
          <button v-if="sourceLines.length" class="button secondary" type="button" :aria-pressed="isSaved" @click="bookmark">{{ isSaved ? '移除书签' : '添加书签' }}</button>
        </div>
      </div>
      <p v-if="busy" class="state" role="status">正在读取源码…</p>
      <p v-else-if="fault" class="state" role="alert">{{ fault }}</p>
      <template v-else-if="activeFile">
        <section class="file-info">
          <div class="file-facts"><span>{{ activeFile.language }}</span><span>{{ activeFile.role }}</span><span :class="{ complete: activeFile.status === '已讲解' }">{{ activeFile.status }}</span><span v-if="activeFile.lines">原文 {{ activeFile.lines }} 行</span><span v-if="activeFile.covered">{{ activeFile.covered }} / {{ activeFile.eligible }} 非空行已讲解</span></div>
          <p>{{ lesson?.overview || activeFile.summary }}</p>
          <p v-if="lesson?.ranges?.length" class="line-links">
            <a v-for="[first, last] in lesson.ranges" :key="first" :href="fileHref(activeFile.path, first)">已讲解第 {{ first }}–{{ last }} 行</a>
          </p>
          <details :open="moreOpen || undefined" @toggle="moreOpen = ($event.target as HTMLDetailsElement).open">
            <summary>文件职责、依赖与阅读线索</summary>
            <dl class="file-details">
              <div><dt>归属</dt><dd>{{ activeFile.origin }}</dd></div>
              <div><dt>前置知识</dt><dd>{{ lesson?.prerequisite || activeFile.prerequisite }}</dd></div>
              <div v-if="lesson"><dt>调用方</dt><dd>{{ lesson.callers }}</dd></div>
              <div v-if="lesson"><dt>依赖</dt><dd>{{ lesson.dependencies }}</dd></div>
              <div v-if="lesson"><dt>输入</dt><dd>{{ lesson.input }}</dd></div>
              <div v-if="lesson"><dt>结果</dt><dd>{{ lesson.output }}</dd></div>
              <div v-if="!lesson && activeFile.reason"><dt>处理说明</dt><dd>{{ activeFile.reason }}</dd></div>
              <div v-if="activeFile.evidence.length"><dt>技术定位</dt><dd class="line-links"><a v-for="e in activeFile.evidence" :key="e.tag" :href="fileHref(activeFile.path, e.line)" :title="e.text">{{ e.tag }} · L{{ e.line }}</a></dd></div>
              <div v-if="activeFile.sections.length"><dt>组件分段</dt><dd class="line-links"><a v-for="s in activeFile.sections" :key="s.line" :href="fileHref(activeFile.path, s.line)">{{ s.name }} · {{ s.language }} · L{{ s.line }}</a></dd></div>
              <div v-if="activeFile.references?.length"><dt>文件名引用候选</dt><dd class="line-links"><a v-for="r in activeFile.references" :key="r.path + ':' + r.line" :href="fileHref(r.path, r.line)">{{ r.path }} · L{{ r.line }}</a></dd></div>
            </dl>
          </details>
        </section>
        <div class="reader-grid">
          <aside class="file-tree" :class="{ 'is-open': treeOpen }" aria-label="文件树">
            <div class="pane-title"><strong>同目录文件</strong><a href="?view=index">查找</a></div>
            <div class="sibling-files"><a v-for="item in siblingFiles" :key="item.id" :href="fileHref(item.path)" :aria-current="item.path === activeFile.path ? 'page' : undefined" :title="item.path">{{ item.path.split('/').at(-1) }}</a></div>
          </aside>
          <section class="code-pane" aria-label="原始源码">
            <div class="pane-title"><strong>原始源码</strong><div class="code-actions">
              <a :href="download(activeFile)" :download="fileName">下载</a>
              <button v-if="sourceLines.length" type="button" @click="copyText(raw, '已复制完整源码')">复制源码</button>
            </div></div>
            <p v-if="activeFile.binary" class="state">二进制资源，{{ activeFile.bytes.toLocaleString('zh-CN') }} 字节。使用下载按钮查看原件。</p>
            <p v-else-if="!sourceLines.length" class="state">原文件为空。</p>
            <template v-else>
              <details v-if="activeFile.symbols.length" class="symbol-list"><summary>文件结构（{{ activeFile.symbols.length }}）</summary><div class="line-links">
                <a v-for="symbol in activeFile.symbols" :key="symbol.line" :href="fileHref(activeFile.path, symbol.line)">{{ symbol.name }} · L{{ symbol.line }}</a>
              </div></details>
              <div class="source-scroll" tabindex="0" aria-label="可滚动代码区">
                <template v-for="item in windowLines" :key="item.number">
                  <div :id="'L' + item.number" class="code-row" :class="{ current: line === item.number }">
                    <button type="button" class="line-number" :aria-label="'第 ' + item.number + ' 行'" :aria-current="line === item.number ? 'true' : undefined"
                      @click="select(item.number)" @keydown="keyboard($event, item.number)">{{ item.number }}</button>
                    <code v-html="item.html"></code>
                  </div>
                  <div v-if="item.number === line" class="inline-note">
                    <strong>第 {{ line }} 行</strong><p>{{ noteText }}</p>
                    <button type="button" @click="copyText(locationForShare(), '已复制行链接')">复制行链接</button>
                  </div>
                </template>
              </div>
              <div v-if="sourceLines.length > linesPerPage" class="source-pagination">
                <button type="button" :disabled="sourcePage === 0" @click="select((sourcePage - 1) * linesPerPage + 1)">上一段</button>
                <span>{{ sourcePage * linesPerPage + 1 }}–{{ Math.min((sourcePage + 1) * linesPerPage, sourceLines.length) }} / {{ sourceLines.length }}</span>
                <button type="button" :disabled="(sourcePage + 1) * linesPerPage >= sourceLines.length" @click="select((sourcePage + 1) * linesPerPage + 1)">下一段</button>
              </div>
            </template>
          </section>
          <aside v-if="sourceLines.length" class="explanation" aria-label="中文讲解">
            <div class="pane-title"><strong>中文讲解</strong><button type="button" @click="copyText(locationForShare(), '已复制行链接')">复制行链接</button></div>
            <div class="explanation-content">
              <p class="overline">{{ lineNote && lineNote.start !== lineNote.end ? '第 ' + lineNote.start + '–' + lineNote.end + ' 行' : '第 ' + line + ' 行' }}</p>
              <p aria-live="polite">{{ noteText }}</p>
              <a class="line-back" :href="fileHref(requestedFile, line)" @click.stop.prevent="scrollToLine(true)">定位到第 {{ line }} 行</a>
            </div>
            <details v-if="lesson" class="analogy"><summary>用 Python / C 理解</summary><p>{{ lesson.analogy }}</p></details>
            <div v-if="lesson?.related.length" class="related"><strong>接下来读</strong><ul><li v-for="item in lesson.related" :key="item.path + item.line"><a :href="fileHref(item.path, item.line)">{{ item.title }}</a></li></ul></div>
          </aside>
        </div>
      </template>
    </main>
    <main v-else id="main" class="shell state"><h1>页面不存在</h1><a href="?">回到首页</a></main>

    <footer class="footer shell">
      <span>Rolling-Memory 源码学习站 · 本地个人学习</span>
      <div><a :href="fileHref('LICENSE')">许可证</a><a :href="fileHref('NOTICE')">版权及第三方声明</a><a :href="fileHref('THIRD_PARTY_LICENSES/MIT-ATM-Bench.txt')">ATM-Bench 许可</a><a :href="root + '../SITE-DEPENDENCY-LICENSES.txt'" target="_blank" rel="noreferrer">建站依赖许可</a></div>
    </footer>
    <div v-if="statusMessage" class="toast" role="status">{{ statusMessage }}</div>
  </div>
</template>
