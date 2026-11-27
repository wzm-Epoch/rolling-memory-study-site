"""Generate the offline learning catalog from the pinned Git tree."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'public' / 'catalog'
COMMIT = 'bc450ab285aa5017ebba1fcda5403303b516d751'
BASE = 'https://github.com/rocareer/rolling-memory/blob/' + COMMIT
SAMPLES = {'cmd/rmem/main.go': 'cli', 'internal/memory/recall/locus_scope.go': 'anchor'}
ANNOTATED = {
    **SAMPLES,
    'internal/core/block_store.go': 'core-block-store',
    'internal/core/block_store_lock_other.go': 'core-block-store-lock-other',
    'internal/core/block_store_lock_unix.go': 'core-block-store-lock-unix',
    'internal/core/csr_build_aux.go': 'core-csr-build-aux',
    'internal/core/csr_mmap_other.go': 'core-csr-mmap-other',
    'internal/core/csr_mmap_unix.go': 'core-csr-mmap-unix',
    'internal/core/delivery_decay.go': 'core-delivery-decay',
    'internal/core/doc_blocks.go': 'core-doc-blocks',
    'internal/core/stage3_hook.go': 'core-stage3-hook',
    'internal/core/term_blocks.go': 'core-term-blocks',
    'internal/core/termdoc_alias.go': 'core-termdoc-alias',
    'internal/core/verification_gain.go': 'core-verification-gain',
    'internal/mcp/recall_budget_test.go': 'mcp-budget',
    'admin/cmd/migrate/migrations/000004_admin_logs_index.up.sql': 'admin-index-up',
    'admin/cmd/migrate/migrations/000004_admin_logs_index.down.sql': 'admin-index-down',
    'hooks/hooks.json': 'prompt-hook',
    'skill_resources.go': 'embedded-skill',
    'internal/memory/facade/import_canonical_test.go': 'import-receipt',
    'internal/memory/facade/import_snapshot_test.go': 'import-snapshot',
    'internal/memory/facade/memory.go': 'import-entry',
    'internal/mcp/mcp.go': 'mcp-recall-path',
    'internal/memory/recall/result.go': 'recall-projection',
    'internal/memory/localvault/canonical_store.go': 'canonical-transaction',
    'internal/core/store.go': 'core-ingest-transaction',
    'internal/core/index.go': 'core-index-build',
    'internal/core/index_append_fast.go': 'core-index-append',
    'internal/core/index_from_index.go': 'core-index-rebuild',
    'internal/core/apply_docs_test.go': 'core-apply-docs-test',
    'internal/core/store_ingest_tx_test.go': 'core-ingest-test',
    'internal/core/store_citation_fidelity_adversarial_test.go': 'sqlite-citation-test',
    'internal/core/store_extflags_persist_fidelity_adversarial_test.go': 'sqlite-extflags-test',
    'internal/memory/facade/local_vault.go': 'recall-candidates-delivery',
    'internal/memory/facade/recall_dedupe.go': 'recall-delivery-caps',
    'internal/memory/localvault/ingest_queue_test.go': 'queued-apply-tests',
    'internal/memory/localvault/client.go': 'client-candidates',
    'internal/memory/localvault/local_candidates.go': 'local-candidate-limit',
    'internal/memory/localvault/local_candidates_test.go': 'local-candidate-tests',
    'internal/memory/localvault/vault.go': 'vault-candidate-ranking',
    'internal/memory/localvault/core_engine_csr.go': 'snapshot-engine-bridge',
    'internal/core/pipeline.go': 'core-search-overlay',
    'internal/core/engine_close_mmap_adversarial_test.go': 'core-engine-close-test',
    'internal/core/pipeline_cluster.go': 'cluster-search-evidence',
    'internal/core/cluster_state_aggregates.go': 'core-cluster-incremental',
    'internal/core/pipeline_state.go': 'core-query-scratch',
    'internal/core/unit_relations.go': 'core-unit-relations',
    'internal/core/endorse_parallel.go': 'core-endorse-parallel',
    'internal/core/endorse_parallel_test.go': 'core-endorse-parallel-test',
    'internal/core/unit_relations_parallel_test.go': 'core-unit-relations-parallel-test',
    'internal/core/unit_relations_pool_reset_adversarial_test.go': 'core-unit-relations-pool-reset-test',
    'internal/core/wide_relation_slot_exactness_adversarial_test.go': 'core-wide-relation-slot-test',
    'internal/core/closest_packed_slot_test.go': 'core-closest-packed-slot-test',
    'internal/core/linespan_cocitation_test.go': 'core-linespan-cocitation-test',
    'internal/core/sparse_vec.go': 'core-sparse-vector',
    'internal/core/sparse_vec_test.go': 'core-sparse-vector-test',
    'internal/core/delivery_groups.go': 'core-delivery-groups',
    'internal/core/external_citations.go': 'core-external-citations',
    'internal/core/external_citations_test.go': 'core-external-citations-test',
    'internal/core/episodic_component_test.go': 'core-episodic-component-test',
    'internal/core/csr_disk.go': 'core-disk-hydration',
    'internal/core/pipeline_select.go': 'core-cluster-selection',
    'internal/core/calendar_occupancy.go': 'core-calendar-occupancy',
    'internal/core/delta_overlay_test.go': 'core-delta-overlay-test',
    'internal/memory/localvault/core_bridge_enabled.go': 'blind-query-bridge',
    'internal/memory/localvault/ingest_queue.go': 'queue-leases',
    'internal/episodicunit/episodicunit.go': 'episodic-units',
    'internal/episodicunit/episodicunit_test.go': 'unit-tests',
    'internal/episodic/unit_text.go': 'unit-text',
    'internal/memory/localvault/episodic_index.go': 'episodic-index-write',
    'sdk/go/local/store_persistence_test.go': 'sdk-store-test',
}
LANGUAGES = dict(zip(
    '.go .vue .ts .sql .scss .r .js .mjs .sh .ps1 .cmd .html .tmpl .yaml .yml .json .toml .md .txt .mod .sum .svg'.split(),
    ['Go', 'Vue', 'TypeScript', 'SQL', 'SCSS', 'R', 'JavaScript', 'JavaScript', 'Shell', 'PowerShell', 'Windows Batch', 'HTML', 'Go Template', 'YAML', 'YAML', 'JSON', 'TOML', 'Markdown', '文本', 'Go Module', 'Go Module', 'SVG'],
))
CURATED = {
    'internal/core/block_store.go': ('实现', '不可变块文件加 manifest 的发布与读取；Linux/macOS 构建提供目录文件锁，块文件用 O_EXCL 创建，临时清单重命名发布，其他平台不承诺防并发发布。'),
    'internal/core/block_store_lock_other.go': ('实现', '在非 darwin/linux 构建下把块存储文件锁实现为空操作，保证接口可编译。'),
    'internal/core/block_store_lock_unix.go': ('实现', '在 darwin/linux 构建下用 flock 对块存储文件句柄加独占锁与解锁。'),
    'internal/core/csr_build_aux.go': ('实现', '把可重建的簇聚合充分统计量写入 .rmba 辅助件，并在重新打开 .zcsr 时校验代、单元序与聚合模式后挂回引擎。'),
    'internal/core/csr_mmap_other.go': ('实现', '非 darwin/linux 构建用 os.ReadFile 一次性读入 CSR 文件，并返回空释放函数。'),
    'internal/core/csr_mmap_unix.go': ('实现', 'darwin/linux 构建把 CSR 文件只读 mmap 到内存，返回字节视图与 Munmap 释放函数。'),
    'internal/core/delivery_decay.go': ('实现', '为已排序命中计算零地板衰减参考、自然衰减前缀，并把显著覆盖地板与衰减窗口耦合成最终交付前缀。'),
    'internal/core/doc_blocks.go': ('实现', '把簇状态的文档行按 unit 连续区间切成不可变块，块内重编号位置池与宽坐标，并提供按 unit 查询与全局重组。'),
    'internal/core/stage3_hook.go': ('实现', 'Stage3 增量接口只接受正且有限的一跳/二跳增益，代码先筛除无效项再累加，没有上限钳位。'),
    'internal/core/term_blocks.go': ('实现', '把内存倒排按 unit 连续区间切成不可变 term 块，提供跨块整数统计、游标遍历、查询期质量重算与安全的尾部追加。'),
    'internal/core/termdoc_alias.go': ('实现', '本文件用 termdoc 叶包作唯一真源，使 index.go/pipeline.go 等指定 portable 文件避免外部 import，而本文件仍直接导入 termdoc。'),
    'internal/core/verification_gain.go': ('实现', '把记录被后续命中重复验证的次数转成连续对数乘子，零次验证返回 1。'),
    'cmd/rmem/main.go': ('CLI 入口', '短命令 rmem 的进程入口。把参数切片和三个标准流交给 cli.Main，再把整数退出码交给操作系统。'),
    'cmd/rolling-memory/main.go': ('CLI 入口', '完整命令名 rolling-memory 的进程入口，与 rmem 共用 cli.Main。'),
    'internal/cli/dispatch.go': ('CLI 调度', '解析参数，处理帮助、版本和错误，再按命令调度业务并返回退出码。'),
    'internal/cli/cli_test.go': ('测试', '使用内存缓冲区收集命令行输出，断言帮助、版本和错误时的退出码。'),
    'internal/memory/recall/locus_scope.go': ('检索与排序', '使用正则提取或剥离工作区锚，在交付时对条带进行稳定分区。'),
    'internal/memory/facade/memory.go': ('检索与排序', '定义 Memory 门面与 Recall 入口，按模式选择检索路径。'),
    'internal/memory/facade/memory_test.go': ('测试', '包含本地导入后能召回规范化内容的测试。'),
    'internal/mcp/mcp.go': ('MCP 协议', 'MCP 服务端与 recall 请求参数、响应的适配。'),
    'internal/mcp/tools.go': ('MCP 协议', 'MCP 工具声明及输入参数。'),
    'internal/memory/facade/import_canonical_test.go': ('测试', '检查 JSONL 导入收据、来源指针、空身份以及重导幂等性。'),
    'internal/mcp/recall_budget_test.go': ('测试', '检查 recallRequest 的默认预算和 caps.raw、caps.bands 的边界。'),
    'internal/episodicunit/episodicunit.go': ('规范化导入', '渲染段文本、切分单元，按 scope 和内容生成文档标识及来源指针。'),
    'internal/memory/localvault/episodic_index.go': ('数据库读写', '验证并记录原文件指针、内容及索引一致性，写入来源与规范索引。'),
    'internal/memory/recall/result.go': ('检索与排序', '定义统一检索结果，组装 full 与 probe 的工具输出。'),
    'internal/core/store.go': ('数据库读写', '定义规范文档、词项和引用表，管理写入和查询。'),
    'internal/core/index.go': ('实现', '构建内存倒排与派生质量，支持查找、从 CSR 重建和导出文档。'),
    'internal/core/pipeline.go': ('实现', '维护引擎、映射、叠加和索引增删，并实现候选评分与扩散。'),
    'admin/web/src/views/admin/plugin/rolling-memory/recall.vue': ('管理界面', '管理界面的 Recall 调试页。'),
}
TECH = {
    'Vue': r'''from\s*['"]vue['"]|\bv-(?:if|for|model|bind|on)\b''',
    'Pinia': r'''from\s*['"]pinia['"]''',
    'Vue Router': r'''from\s*['"]vue-router['"]|<router-view\b''',
    'Element Plus': r'''from\s*['"]element-plus(?:/[^'"]*)?['"]|<el-[a-z-]+\b''',
    'Vite': r'''from\s*['"]vite['"]|import\.meta\.env''',
    'GORM': r'"gorm\.io/gorm(?:/[^"]*)?"',
    'SQLite': r'"(?:modernc\.org/sqlite|gorm\.io/driver/sqlite|github\.com/glebarez/sqlite)"|\bPRAGMA\s+\w+|sqlite_master',
    'ECharts': r'''from\s*['"](?:echarts|vue-echarts)(?:/[^'"]*)?['"]''',
    'MCP': r'"(?:github\.com/rocareer/rolling-memory/internal/mcp|tools/list|tools/call)"',
    'Go + SQL': r'(?i)(?:SELECT .+ FROM |CREATE TABLE |INSERT INTO )',
}
ASSETS = {'.png', '.webp', '.svg', '.ico', '.woff2', '.ttf', '.pdf', '.gz'}
ROLE_GROUPS = [
    ('internal/cli/', 'CLI 调度'), ('internal/mcp/', 'MCP 协议'), ('internal/db/', '数据库读写'),
    (('internal/memory/recall/', 'internal/text/'), '检索与排序'), ('admin/web/', '管理界面'),
    ('admin/', '管理后台'), (('sdk/', 'hooks/', 'examples/', 'internal/harness/'), 'SDK 与集成'),
    (('research/', 'internal/eval/', 'internal/e2e/'), '研究与评测'),
]
MODULES = [
    ('admin/web/', '管理 Web'), ('admin/', '管理 Go'), ('sdk/', 'SDK'), ('research/', '研究'),
    (('hooks/', 'examples/', 'internal/harness/', 'bin/', 'install.'), '宿主集成'),
    (('internal/', 'cmd/', 'go.', 'skill_resources.go'), 'Go 核心'),
]


def sha(value):
    return hashlib.sha256(value).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')


def git(repo, *args):
    return ['git', '-c', f'safe.directory={repo.as_posix()}', '-C', str(repo), *args]


def blobs(repo, entries):
    with subprocess.Popen(git(repo, 'cat-file', '--batch'), stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for mode, oid, path in entries:
            process.stdin.write(oid.encode() + b'\n')
            process.stdin.flush()
            found, kind, size = process.stdout.readline().decode().split()
            data = process.stdout.read(int(size))
            if found != oid or kind != 'blob' or len(data) != int(size) or process.stdout.read(1) != b'\n':
                raise ValueError(f'Incomplete Git blob: {path}')
            yield mode, oid, path, data
        process.stdin.close()
        if process.wait():
            raise RuntimeError('git cat-file failed')


def classify(path, ext, language, lines):
    name = PurePosixPath(path).name
    if lines is None or ext.lower() in ASSETS:
        return '资源', '参考', '保留资源原件。文件名引用只作为查找使用位置的线索。'
    if name in ('LICENSE', 'NOTICE', 'LICENSE.txt', 'OFL.txt') or path.startswith('THIRD_PARTY_LICENSES/'):
        return '许可声明', '参考', '保留版权、许可或来源声明。'
    if name in ('go.sum', 'package-lock.json', 'pnpm-lock.yaml'):
        tool = {'go.sum': 'Go modules', 'package-lock.json': 'npm', 'pnpm-lock.yaml': 'pnpm'}[name]
        return '依赖锁定', '参考', f'{tool} 维护的依赖锁定或校验数据。'
    if any(re.match(r'// Code generated .* DO NOT EDIT\.', line) for line in lines[:35]):
        return '生成源码', '需复核', '存在生成标记，生成器、使用方及手写差异待核对。'
    if path.startswith('testdata/'):
        return '测试数据', '参考', '测试或金标数据。'
    if language == 'Markdown':
        if re.match(r'^(?:\.[\w-]+-plugin/|\.agents/|skills/|commands/|hooks/)', path):
            return '宿主指令', '待讲解', '宿主或技能指令，实际消费位置待核对。'
        return '文档', '参考', '仓库说明文档，保留原文。'
    if name.endswith('_test.go'):
        return '测试', '待讲解', '测试的数据、调用与断言待精读。'
    if path in CURATED:
        return CURATED[path][0], '待讲解', ''
    if language == 'SQL':
        role = '数据库迁移' if '/migrations/' in path else '数据库定义'
    elif language in ('Shell', 'PowerShell', 'Windows Batch'):
        role = '脚本'
    elif language in ('Go Template', 'HTML'):
        role = '模板与页面'
    elif language in ('JSON', 'YAML', 'TOML', 'Go Module') or name.startswith('.') or name == 'VERSION':
        role = '配置与构建'
    else:
        role = next((label for prefix, label in ROLE_GROUPS if path.startswith(prefix)), '实现')
    return role, '待讲解', ''


def inspect(language, lines):
    symbols, evidence, sections, imports = [], {}, [], []
    import_block = False
    for n, line in enumerate(lines, 1):
        symbol = None
        if language == 'Go':
            symbol = re.match(r'^(?:func\s+(?:\([^)]*\)\s*)?|type\s+|var\s+|const\s+)(\w+)', line)
            import_block = (import_block and line.strip() != ')') or bool(re.match(r'^import\s*\(', line))
            package = re.match(r'^\s*(?:import\s+)?(?:[\w.]+\s+)?"([\w./-]+)"\s*(?://.*)?$', line)
            if package and (import_block or line.startswith('import ')):
                imports.append(dict(line=n, name=package[1]))
        elif language in ('Vue', 'TypeScript', 'JavaScript'):
            symbol = re.match(r'^\s*(?:export\s+)?(?:async\s+)?(?:function|const|class|type|interface)\s+([A-Za-z_$][\w$]*)', line)
            if language == 'Vue':
                section = re.match(r'^\s*<(template|script|style)\b([^>]*)>', line)
                if section:
                    tag, attrs = section.groups()
                    lang = re.search(r'''\blang=["']([^"']+)''', attrs)
                    known = {'ts': 'TypeScript', 'scss': 'SCSS'}
                    label = known.get(lang[1], lang[1]) if lang else {'template': 'HTML', 'script': 'JavaScript', 'style': 'CSS'}[tag]
                    sections.append(dict(name=tag, line=n, language=label))
        elif language == 'SQL':
            symbol = re.match(r'^\s*CREATE\s+(?:UNIQUE\s+)?(?:TABLE|INDEX|TRIGGER|VIEW)\s+(?:IF NOT EXISTS\s+)?["]?([\w.]+)', line, re.I)
        if symbol:
            symbols.append(dict(name=symbol[1], line=n))
        if language in ('Go', 'SQL', 'TypeScript', 'Vue', 'JavaScript') and not line.lstrip().startswith(('//', '--', '<!--')):
            for name, pattern in TECH.items():
                if name not in evidence and (name != 'Go + SQL' or language == 'Go') and re.search(pattern, line):
                    evidence[name] = dict(tag=name, line=n, text=line.strip()[:160])
    if imports and all('.' not in item['name'].split('/')[0] and item['name'] != 'C' for item in imports):
        evidence['仅直接导入标准库'] = dict(tag='仅直接导入标准库', line=imports[0]['line'], text=imports[0]['name'])
    return symbols, list(evidence.values()), sections, imports


def annotate(path, oid, lines):
    if path not in ANNOTATED:
        return None
    lesson = json.loads((ROOT / 'content' / (ANNOTATED[path] + '.json')).read_text(encoding='utf-8'))
    if lesson.pop('gitBlob') != oid:
        raise ValueError(f'Annotation baseline mismatch: {path}')
    seen, notes = set(), []
    for start, end, body in lesson.pop('notes'):
        coverage = set(range(start, end + 1))
        if start < 1 or end > len(lines) or end < start or coverage & seen or not body.strip():
            raise ValueError(f'Invalid annotation {path}:{start}-{end}')
        if start < end and any(not lines[n - 1].lstrip().startswith(('//', '--')) for n in coverage):
            raise ValueError(f'Only related comments may share an annotation: {path}:{start}-{end}')
        seen |= coverage
        notes.append(dict(start=start, end=end, body=body, path=path, commit=COMMIT,
                          sha256=sha('\n'.join(lines[start - 1:end]).encode())))
    ranges = lesson.get('ranges')
    scope = set(range(1, len(lines) + 1)) if ranges is None else set()
    for start, end in ranges or []:
        covered = set(range(start, end + 1))
        if start < 1 or end < start or end > len(lines) or scope & covered:
            raise ValueError(f'Invalid annotation scope: {path}:{start}-{end}')
        scope |= covered
    required = {n for n in scope if lines[n - 1].strip()}
    if not required or required != seen:
        raise ValueError(f'Annotation scope mismatch: {path}: {sorted(required ^ seen)}')
    by_body = defaultdict(list)
    for note in notes:
        by_body[note['body']].append(note)
    for body, same in by_body.items():
        if len(same) < 2:
            continue
        if path == 'internal/core/unit_relations.go' and all(n['start'] >= 160 and n['end'] <= 405 for n in same):
            continue
        raise ValueError(f'Duplicate annotation text: {path}:{same[0]["start"]}')
    return dict(**lesson, notes=notes, covered=len(seen), whitespace=len(scope) - len(required))


def build(repo):
    if subprocess.check_output(git(repo, 'rev-parse', 'HEAD')).decode().strip() != COMMIT:
        raise ValueError(f'Expected HEAD at {COMMIT}')
    entries = []
    tree = subprocess.check_output(git(repo, 'ls-tree', '-rz', COMMIT))
    for entry in tree.rstrip(b'\0').split(b'\0'):
        header, path = entry.split(b'\t', 1)
        mode, kind, oid = header.decode().split()
        if kind != 'blob':
            raise ValueError(f'Unexpected tree entry: {path!r}')
        entries.append((mode, oid, path.decode()))
    if len(entries) != 1683 or len({e[2] for e in entries}) != 1683:
        raise ValueError('Expected 1683 distinct tracked paths')
    records, modules, references = [], defaultdict(list), defaultdict(list)
    asset_names = {PurePosixPath(path).name for _, _, path in entries if PurePosixPath(path).suffix.lower() in ASSETS}
    asset_pattern = re.compile('|'.join(re.escape(name) for name in sorted(asset_names, key=lambda name: (-len(name), name))))
    for n, (mode, oid, path, blob) in enumerate(blobs(repo, entries), 1):
        if path == 'VERSION' and blob.strip() != b'0.0.12':
            raise ValueError('Unexpected VERSION')
        file_id = f'{n:04d}'
        out = DEST / file_id[:2] / file_id
        out.parent.mkdir(parents=True, exist_ok=True)
        name = PurePosixPath(path).name
        ext = PurePosixPath(path).suffix or (name if name.startswith('.') else '')
        try:
            code = blob.decode() if b'\0' not in blob else None
        except UnicodeDecodeError:
            code = None
        lines = None if code is None else re.split(r'\r?\n', code.removesuffix('\n').removesuffix('\r')) if code else []
        language = '二进制' if lines is None else LANGUAGES.get(ext.lower(), '文本')
        if language != 'SVG':
            for number, line in enumerate(lines or [], 1):
                for match in asset_pattern.finditer(line):
                    if len(references[match[0]]) < 12:
                        references[match[0]].append(dict(path=path, line=number))
        symbols, evidence, sections, imports = inspect(language, lines or [])
        module = next((m for prefix, m in MODULES if path.startswith(prefix)), '仓库共用')
        role, status, reason = classify(path, ext, language, lines)
        origin = 'Rolling-Memory 仓库'
        if module.startswith('管理'):
            origin = 'Rolling-Memory 版权声明' if 'Rocareer' in '\n'.join((lines or [])[:12]) else 'AI GO ADMIN 派生区域，文件归属待复核'
        if 'atmofficial_' in path:
            origin = 'ATM-Bench 移植或衍生（见 NOTICE）'
        lesson = annotate(path, oid, lines)
        summary = CURATED[path][1] if path in CURATED else reason or f'{module}中的{role}。文件职责待结合调用点核对。'
        orders = {'CLI 入口': 1, 'CLI 调度': 1, '检索与排序': 5, 'MCP 协议': 4, '数据库读写': 6, '数据库迁移': 6, '管理界面': 7, '管理后台': 7}
        eligible = sum(bool(line.strip()) for line in (lines or [])) if status == '待讲解' else 0
        if lesson:
            status = '已讲解' if lesson['covered'] == eligible else '部分讲解'
        item = dict(id=file_id, path=path, module=module, language=language, extension=ext, mode=mode,
                    lines=None if lines is None else len(lines), bytes=len(blob), sha256=sha(blob), gitBlob=oid,
                    binary=lines is None, role=role, status=status, origin=origin,
                    reason=reason, summary=summary, order=2 if SAMPLES.get(path) == 'anchor' else orders.get(role, 8),
                    prerequisite={'Go': 'Go 包与函数', 'Vue': 'HTML、TypeScript 与组件', 'SQL': '关系表与 SQL', 'R': 'R 向量'}.get(language, language),
                    symbols=symbols, evidence=evidence, sections=sections, imports=imports,
                    covered=lesson['covered'] if lesson else 0,
                    firstExplained=lesson['notes'][0]['start'] if lesson else None,
                    eligible=eligible)
        records.append(item)
        modules[module].append(item)
        out.with_suffix('.bin' if lines is None else '.txt').write_bytes(blob)
        if lesson:
            write_json(out.with_suffix('.notes.json'), lesson)
    for item in records:
        if item['role'] == '资源':
            item['references'] = references[PurePosixPath(item['path']).name]
    shards = []
    for n, (module, rows) in enumerate(modules.items(), 1):
        filename = f'index-{n}.json'
        write_json(DEST / filename, rows)
        shards.append(dict(module=module, file=filename, count=len(rows), covered=sum(r['covered'] for r in rows),
                           eligible=sum(r['eligible'] for r in rows)))
    write_json(DEST / 'manifest.json', dict(
        commit=COMMIT, version='0.0.12', base=BASE, count=len(records), shards=shards,
        routes=[dict(id=r['id'], path=r['path'], module=r['module']) for r in records],
        extensions=dict(Counter(r['extension'] for r in records).most_common()),
        status=dict(Counter(r['status'] for r in records)), goTests=sum(r['path'].endswith('_test.go') for r in records),
        samples={SAMPLES[r['path']]: r['id'] for r in records if r['path'] in SAMPLES},
    ))
    columns = 'path module language extension role status origin lines bytes sha256 gitBlob covered eligible summary reason'.split()
    with (DEST / 'inventory.csv').open('w', encoding='utf-8-sig', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(records)
    print(f'{COMMIT} · {len(records)} paths · {sum(r["covered"] for r in records)} annotated nonblank lines')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repository', type=Path)
    build(parser.parse_args().repository.resolve())
