"""Audit the portable catalog, source hashes and teaching links."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
COMMIT = 'bc450ab285aa5017ebba1fcda5403303b516d751'


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(catalog):
    manifest = load(catalog / 'manifest.json')
    require((manifest['commit'], manifest['version'], manifest['count']) == (COMMIT, '0.0.12', 1683), 'Unexpected teaching revision')
    rows = [item for shard in manifest['shards'] for item in load(catalog / shard['file'])]
    by_path = {item['path']: item for item in rows}
    by_id = {item['id']: item for item in rows}
    require(len(rows) == len(by_path) == len(by_id) == 1683, 'Duplicate or missing rows')
    require({(r['id'], r['path'], r['module']) for r in manifest['routes']} ==
            {(r['id'], r['path'], r['module']) for r in rows}, 'Route disagreement')
    require(Counter(r['status'] for r in rows) == manifest['status'], 'Status totals disagree')
    require(Counter(r['extension'] for r in rows) == manifest['extensions'], 'Extension totals disagree')
    require(sum(r['path'].endswith('_test.go') for r in rows) == manifest['goTests'] == 476, 'Different Go test count')
    with (catalog / 'inventory.csv').open(encoding='utf-8-sig', newline='') as handle:
        csv_rows = list(csv.DictReader(handle))
        require(len(csv_rows) == 1683 and {(r['path'], r['sha256']) for r in csv_rows} ==
                {(r['path'], r['sha256']) for r in rows}, 'Inventory disagreement')
    totals = Counter()
    read_lessons = []
    for item in rows:
        path, file_id = item['path'], item['id']
        binary = item['binary']
        base = catalog / file_id[:2] / file_id
        blob = base.with_suffix('.bin' if binary else '.txt').read_bytes()
        require(len(blob) == item['bytes'] and hashlib.sha256(blob).hexdigest() == item['sha256'], f'Drift: {path}')
        git_blob = b'blob ' + str(len(blob)).encode() + b'\0' + blob
        require(hashlib.sha1(git_blob).hexdigest() == item['gitBlob'], f'Git object mismatch: {path}')
        if binary:
            continue
        raw = blob.decode()
        lines = re.split(r'\r?\n', re.sub(r'\r?\n\Z', '', raw)) if raw else []
        require(len(lines) == item['lines'], f'Line count mismatch: {path}')
        for group in ('symbols', 'evidence', 'sections', 'imports'):
            require(all(1 <= e['line'] <= len(lines) for e in item[group]), f'Invalid {group} line: {path}')
        if item['status'] not in ('已讲解', '部分讲解'):
            require(item['covered'] == 0, f'Untracked note count: {path}')
            continue
        lesson = load(base.with_suffix('.notes.json'))
        ranges = lesson.get('ranges', [[1, len(lines)]])
        scope = set()
        for start, end in ranges:
            section = set(range(start, end + 1))
            require(1 <= start <= end <= len(lines) and not scope & section, f'Invalid lesson scope: {path}:{start}-{end}')
            scope |= section
        all_nonblank = {i for i, line in enumerate(lines, 1) if line.strip()}
        expected = scope & all_nonblank
        counted = set()
        for note in lesson['notes']:
            first, last = note['start'], note['end']
            covered = set(range(first, last + 1))
            require(first <= last and not counted & covered and covered <= expected and note['body'].strip(), f'Invalid note: {path}:{first}')
            require(note['path'] == path and note['commit'] == COMMIT, f'Invalid annotation origin: {path}:{first}')
            require(hashlib.sha256('\n'.join(lines[first - 1:last]).encode()).hexdigest() == note['sha256'], f'Annotation drift: {path}:{first}')
            counted |= covered
            totals['shared_lines'] += len(covered) if last > first else 0
        require(counted == expected and len(counted) == item['covered'] == lesson['covered'], f'Missing note: {path}')
        require(bool(counted) and len(all_nonblank) == item['eligible'], f'Invalid denominator: {path}')
        require((counted == all_nonblank) == (item['status'] == '已讲解'), f'Invalid note status: {path}')
        require(item['firstExplained'] == min(counted), f'Invalid first explained line: {path}')
        require(lesson['whitespace'] == len(scope) - len(counted), f'Invalid blank line count: {path}')
        totals[item['status']] += 1
        totals['covered'] += len(counted)
        totals['whitespace'] += len(scope) - len(counted)
        read_lessons.append((file_id, lesson))
    lesson_ids = {file_id for file_id, _ in read_lessons}
    for key, file_id in manifest['samples'].items():
        require(file_id in lesson_ids and file_id in by_id, f'Missing sample {key}')
    for _, lesson in read_lessons:
        for target in lesson['related']:
            require(target['path'] in by_path and 1 <= target['line'] <= by_path[target['path']]['lines'], f'Broken reading link: {target}')
    chapter_count = 0
    for markdown in (ROOT / 'content').glob('*.md'):
        chapter_count += 1
        for target, line in re.findall(r'\?file=([^#)]+)#L(\d+)', markdown.read_text(encoding='utf-8')):
            path = unquote(target)
            require(path in by_path and 1 <= int(line) <= by_path[path]['lines'], f'Broken chapter link: {path} L{line}')
    if chapter_count:
        print(f'{chapter_count} course texts and their source links checked.')
    require({'LICENSE', 'NOTICE', 'THIRD_PARTY_LICENSES/MIT-ATM-Bench.txt', 'admin/LICENSE', 'admin/NOTICE', 'sdk/LICENSE'} <= by_path.keys(), 'Missing upstream license')
    print(f'{len(rows)} paths and Git blob hashes; {totals["已讲解"]} fully and {totals["部分讲解"]} partially annotated files; '
          f'{totals["covered"]} annotated lines ({totals["shared_lines"]} in comment ranges); '
          f'{totals["whitespace"]} blank lines.')
    for shard in manifest['shards']:
        print(f'{shard["module"]}: {shard["count"]} files; {shard["covered"]}/{shard["eligible"]} lines in the provisional queue')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('catalog', type=Path, nargs='?', default=ROOT / 'dist' / 'catalog')
    verify(parser.parse_args().catalog)
