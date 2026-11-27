import Prism from 'prismjs'
import 'prismjs/components/prism-go'
import 'prismjs/components/prism-typescript'
import 'prismjs/components/prism-sql'
import 'prismjs/components/prism-scss'
import 'prismjs/components/prism-yaml'
import 'prismjs/components/prism-json'
import 'prismjs/components/prism-bash'
import 'prismjs/components/prism-powershell'

const languages: Record<string, string> = {
  Go: 'go', TypeScript: 'typescript', SQL: 'sql', SCSS: 'scss',
  JavaScript: 'javascript', YAML: 'yaml', JSON: 'json', Shell: 'bash',
  PowerShell: 'powershell', HTML: 'markup', SVG: 'markup', Vue: 'markup',
}

export function splitLines(raw: string): string[] {
  return raw ? raw.replace(/\r?\n$/, '').split(/\r?\n/) : []
}

export function highlight(text: string, language: string): string {
  const name = languages[language]
  if (Prism.languages[name]) return Prism.highlight(text, Prism.languages[name], name)
  return text.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
}

export async function copy(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // Older clipboard permissions still allow a user-initiated copy below.
  }
  const field = document.createElement('textarea')
  const focused = document.activeElement
  field.value = text
  field.setAttribute('readonly', '')
  field.style.position = 'fixed'
  field.style.opacity = '0'
  document.body.append(field)
  field.select()
  try {
    return document.execCommand('copy')
  } finally {
    field.remove()
    if (focused instanceof HTMLElement) focused.focus()
  }
}
