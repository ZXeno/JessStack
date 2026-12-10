#!/usr/bin/env node
// Render Mermaid diagrams from stdin with the vendored Pele into one HTML page in a temp dir.
// The page holds inline SVG and CSS only: no scripts, no network. Node 20+, as Pele requires.
import { spawn } from 'node:child_process'
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../../../..')
const { render } = await import(pathToFileURL(join(ROOT, 'vendor/pele/pele.js')).href)
const THEMES = {
  light: {
    css: readFileSync(join(ROOT, 'themes/light.css'), 'utf8'),
    page: ':root { --page-bg: #f3effb; --page-fg: #1a1030; --page-muted: #5b4a85; --page-card: #fdfcff; --page-border: #d9cff0; }',
  },
  dark: {
    css: readFileSync(join(ROOT, 'themes/dark.css'), 'utf8'),
    page: ':root { --page-bg: #07070f; --page-fg: #e9ddff; --page-muted: #a99bd0; --page-card: #110c22; --page-border: #2e1f52; }',
  },
}

const { values: opts } = parseArgs({
  options: {
    title: { type: 'string', default: 'Show me' },
    theme: { type: 'string', default: 'dark' },
    'no-open': { type: 'boolean', default: false },
  },
})

if (!Object.hasOwn(THEMES, opts.theme)) {
  console.error('error: --theme must be light or dark')
  process.exit(1)
}

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

const blocks = readFileSync(0, 'utf8')
  .split(/^====\s*$/m)
  .map((b) => b.trim())
  .filter(Boolean)
if (!blocks.length) {
  console.error('error: no Mermaid source on stdin')
  process.exit(1)
}

const sections = []
const errors = []
blocks.forEach((block, i) => {
  let heading = ''
  let source = block
  const nl = block.indexOf('\n')
  if (block.startsWith('# ') && nl > 0) {
    heading = `<h2>${esc(block.slice(2, nl).trim())}</h2>\n`
    source = block.slice(nl + 1).trim()
  }
  try {
    sections.push(`<section>\n${heading}${render(source).svg}\n</section>`)
  } catch (e) {
    errors.push(`diagram ${i + 1}: ${e.message}`)
  }
})
if (errors.length) {
  console.error(`error: Pele could not render ${errors.length} diagram(s). No page written.\n${errors.join('\n')}`)
  process.exit(1)
}

const page = `<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="${opts.theme}">
<title>${esc(opts.title)}</title>
<style>
${THEMES[opts.theme].css}
${THEMES[opts.theme].page}
body { margin: 0; padding: 2rem; background: var(--page-bg); color: var(--page-fg);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1100px; margin: 0 auto; }
h1 { font-size: 1.5rem; margin: 0 0 1.5rem; }
h2 { font-size: 1.05rem; font-weight: 600; color: var(--page-muted); margin: 0 0 .75rem; }
section { background: var(--page-card); border: 1px solid var(--page-border); border-radius: 8px;
  padding: 1.25rem; margin-bottom: 1.5rem; overflow-x: auto; }
section svg { display: block; margin: 0 auto; }
</style></head><body><main>
<h1>${esc(opts.title)}</h1>
${sections.join('\n')}
</main></body></html>
`

const slug = opts.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'page'
const out = join(mkdtempSync(join(tmpdir(), 'show-me-')), `show-me-${slug}.html`)
writeFileSync(out, page)

if (!opts['no-open']) {
  const [cmd, args] =
    process.platform === 'darwin' ? ['open', [out]]
      : process.platform === 'win32' ? ['cmd', ['/c', 'start', '', out]]
        : ['xdg-open', [out]]
  const child = spawn(cmd, args, { detached: true, stdio: 'ignore' })
  child.on('error', () => {})
  child.unref()
}
console.log(out)
