import type { Manifest, RecordItem, Route } from './types'

export const root = import.meta.env.BASE_URL + 'catalog/'
const shards = new Map<string, Promise<RecordItem[]>>()

export async function read<T>(filename: string, json = true): Promise<T> {
  const response = await fetch(root + filename)
  if (!response.ok) throw new Error(`读取 ${filename} 失败（HTTP ${response.status}）`)
  return json ? response.json() : response.text() as Promise<T>
}

export function moduleIndex(manifest: Manifest, name: string): Promise<RecordItem[]> {
  const previous = shards.get(name)
  if (previous) return previous
  const entry = manifest.shards.find(shard => shard.module === name)
  if (!entry) throw new Error('索引中缺少此模块。')
  const loading = read<RecordItem[]>(entry.file).catch(error => {
    shards.delete(name)
    throw error
  })
  shards.set(name, loading)
  return loading
}

export function sourceName(record: Route, suffix: string) {
  return record.id.slice(0, 2) + '/' + record.id + suffix
}

export function fileHref(path: string, line?: number) {
  return '?file=' + encodeURIComponent(path) + (line ? '#L' + line : '')
}
