import { readdir, readFile, writeFile } from 'node:fs/promises'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../', import.meta.url))
const lock = JSON.parse(await readFile(join(root, 'package-lock.json'), 'utf8'))
const licenses = []
for (const [path, entry] of Object.entries(lock.packages)) {
  if (!path || entry.dev) continue
  const directory = join(root, path)
  const files = (await readdir(directory)).filter(name => /^(licen[cs]e|notice|copying)([._-]|$)/i.test(name))
  if (!files.length) throw new Error('Missing dependency license: ' + path)
  for (const file of files) {
    licenses.push(path + ' @ ' + entry.version + ' · ' + file + '\n\n' +
      (await readFile(join(directory, file), 'utf8')).trim())
  }
}
await writeFile(join(root, 'public', 'SITE-DEPENDENCY-LICENSES.txt'),
  'Rolling-Memory 源码学习站 · 前端依赖许可\n\n' +
  licenses.join('\n\n============================================================\n\n') + '\n')
