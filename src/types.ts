export type Sample = 'cli' | 'anchor'
export interface FileLink { path: string; line: number; title?: string }
export interface SymbolItem { name: string; line: number }
export interface Evidence { tag: string; line: number; text: string }
export interface Route { id: string; path: string; module: string }
export interface RecordItem extends Route {
  language: string; role: string; status: string; summary: string; origin: string
  lines: number | null; bytes: number; sha256: string; gitBlob: string; binary: boolean
  covered: number; eligible: number; firstExplained: number | null
  symbols: SymbolItem[]; evidence: Evidence[]; sections: { name: string; language: string; line: number }[]
  imports: SymbolItem[]; reason: string; prerequisite: string; order: number
  references?: FileLink[]
}
export interface Manifest {
  commit: string; version: string; base: string; count: number
  routes: Route[]; samples: Record<Sample, string>
  shards: { module: string; file: string; count: number; covered: number; eligible: number }[]
}
export interface Annotation { start: number; end: number; body: string; path: string; commit: string; sha256: string }
export interface Lesson {
  title: string; overview: string; prerequisite: string; input: string; output: string
  callers: string; dependencies: string; analogy: string; related: FileLink[]
  notes: Annotation[]; covered: number; whitespace: number; ranges?: [number, number][]
}
export interface ReadingPosition { path: string; line: number }
