"""Run a disposable SQLite experiment using the pinned source catalog."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'dist' / 'catalog'
PIN = 'bc450ab285aa5017ebba1fcda5403303b516d751'


def ddl():
    manifest = json.loads((CATALOG / 'manifest.json').read_text(encoding='utf-8'))
    if manifest['commit'] != PIN:
        raise ValueError('Unexpected teaching commit')
    route = next(row for row in manifest['routes'] if row['path'] == 'internal/core/store.go')
    shard = next(item['file'] for item in manifest['shards'] if item['module'] == route['module'])
    record = next(row for row in json.loads((CATALOG / shard).read_text(encoding='utf-8')) if row['id'] == route['id'])
    key = route['id']
    source = (CATALOG / key[:2] / (key + '.txt')).read_bytes()
    if sha256(source).hexdigest() != record['sha256']:
        raise ValueError('Source byte hash disagrees with the catalog')
    return re.search(r'const SQLiteSchema = \x60([^\x60]+)\x60', source.decode()).group(1)


def plan(db):
    return [row[3] for row in db.execute(
        'EXPLAIN QUERY PLAN SELECT term_hash FROM rm_terms WHERE unit_id = ?', ('u1',)
    )]


def terms(db):
    return db.execute('SELECT term_hash, unit_id FROM rm_terms ORDER BY term_hash, unit_id').fetchall()


def main():
    with closing(sqlite3.connect(':memory:', cached_statements=0)) as db:
        db.executescript(ddl())
        with db:
            db.executemany('INSERT INTO rm_docs(unit_id, layer, term_count) VALUES (?, ?, ?)',
                           [('u1', 'episodic', 2), ('u2', 'episodic', 1)])
            db.executemany('INSERT INTO rm_terms(term_hash, unit_id, bits_x10) VALUES (?, ?, ?)',
                           [(10, 'u1', 10), (20, 'u1', 20), (20, 'u2', 20)])
        with_index = plan(db)
        db.execute('DROP INDEX rm_terms_unit_idx')
        without_index = plan(db)
        db.execute('CREATE INDEX rm_terms_unit_idx ON rm_terms(unit_id)')
        before = terms(db)
        with db:
            db.execute('DELETE FROM rm_terms WHERE unit_id = ?', ('u1',))
            db.execute('INSERT INTO rm_terms(term_hash, unit_id, bits_x10) VALUES (?, ?, ?)', (30, 'u1', 30))
            db.execute('UPDATE rm_docs SET term_count=1 WHERE unit_id=?', ('u1',))
        after = terms(db)
        if not any('SEARCH' in row and 'rm_terms_unit_idx' in row for row in with_index):
            raise ValueError(f'Expected index search, got {with_index}')
        if not any('SCAN' in row for row in without_index):
            raise ValueError(f'Expected scan, got {without_index}')
        if before != [(10, 'u1'), (20, 'u1'), (20, 'u2')] or after != [(20, 'u2'), (30, 'u1')]:
            raise ValueError(f'Unexpected rows: {before} -> {after}')
        print(f'SQLite {sqlite3.sqlite_version} · {PIN}')
        print(f'with index: {with_index}')
        print(f'without index: {without_index}')
        print(f'terms before: {before}')
        print(f'terms after: {after}')


if __name__ == '__main__':
    main()
