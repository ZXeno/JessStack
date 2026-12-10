#!/usr/bin/env node
// Render one Mermaid diagram to PNG: the vendored Pele draws the SVG with the light or dark theme,
// and an installed browser turns it into pixels. Node 22+, and Chrome, Chromium, Edge, Brave, or Firefox.
// Usage: node render-png.mjs -i diagram.mmd -o diagram.png [--theme light|dark] [--scale 2] [--browser <path>]
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join, resolve } from 'node:path'
import { fileURLToPath, pathToFileURL } from 'node:url'
import { parseArgs } from 'node:util'

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../../../..')
const VIEWPORT = 4096
const TIMEOUT_MS = 60_000
const browsers = new Set()
let work

const { values: opts } = parseArgs({
  options: {
    input: { type: 'string', short: 'i' },
    output: { type: 'string', short: 'o' },
    theme: { type: 'string', default: 'dark' },
    scale: { type: 'string', default: '2' },
    browser: { type: 'string' },
  },
})
if (!opts.input || !opts.output) fail('usage: render-png.mjs -i <diagram.mmd | -> -o <diagram.png> [--theme light|dark] [--scale 2] [--browser <path>]')
if (opts.theme !== 'light' && opts.theme !== 'dark') fail('--theme must be light or dark')
const scale = Number(opts.scale)
if (!(scale > 0 && scale <= 4)) fail('--scale must be a number above 0 and at most 4')

function fail(msg) {
  for (const proc of browsers) proc.kill()
  if (work) rmSync(work, { recursive: true, force: true })
  console.error(`error: ${msg}`)
  process.exit(1)
}

function launch(exe, args, stdio) {
  const proc = spawn(exe, args, { stdio })
  browsers.add(proc)
  proc.on('exit', () => browsers.delete(proc))
  proc.on('error', (e) => fail(`cannot start ${exe}: ${e.message}`))
  return proc
}

// Pele draws the SVG here, so a syntax error stops the run before a browser starts.
function pageHtml(source) {
  let svg
  try {
    svg = render(source).svg
  } catch (e) {
    fail(`Pele could not render the diagram: ${e.message}`)
  }
  return `<!doctype html><html><head><meta charset="utf-8"><style>
${readFileSync(join(ROOT, `themes/${opts.theme}.css`), 'utf8')}
html, body { margin: 0; }
#out { display: inline-block; padding: 16px; background: var(--pele-bg); }
#out svg { display: block; max-width: none; }
</style></head><body><div id="out" class="pele">${svg}</div></body></html>`
}

const BOX = `JSON.stringify((({ x, y, width, height }) => ({ x, y, width: Math.ceil(width), height: Math.ceil(height) }))(document.getElementById('out').getBoundingClientRect()))`

function findBrowser() {
  const home = process.env.HOME ?? process.env.USERPROFILE ?? ''
  const win = [process.env.PROGRAMFILES, process.env['PROGRAMFILES(X86)'], process.env.LOCALAPPDATA].filter(Boolean)
  const chromium = [
    process.env.CHROME_PATH,
    ...['Google Chrome', 'Chromium', 'Microsoft Edge', 'Brave Browser'].map((n) => `/Applications/${n}.app/Contents/MacOS/${n}`),
    ...['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'microsoft-edge', 'brave-browser'].flatMap((n) => [`/usr/bin/${n}`, `/usr/local/bin/${n}`, `/snap/bin/${n}`]),
    ...win.flatMap((d) => [join(d, 'Google/Chrome/Application/chrome.exe'), join(d, 'Microsoft/Edge/Application/msedge.exe'), join(d, 'BraveSoftware/Brave-Browser/Application/brave.exe')]),
  ]
  const firefox = [
    process.env.FIREFOX_PATH,
    '/Applications/Firefox.app/Contents/MacOS/firefox',
    ...['firefox', 'firefox-esr'].flatMap((n) => [`/usr/bin/${n}`, `/usr/local/bin/${n}`, `/snap/bin/${n}`]),
    ...win.map((d) => join(d, 'Mozilla Firefox/firefox.exe')),
    join(home, 'Applications/Firefox.app/Contents/MacOS/firefox'),
  ]
  if (opts.browser && !existsSync(opts.browser)) fail(`--browser ${opts.browser} does not exist`)
  if (opts.browser) return { path: opts.browser, kind: /firefox/i.test(opts.browser) ? 'firefox' : 'chromium' }
  const c = chromium.find((p) => p && existsSync(p))
  if (c) return { path: c, kind: 'chromium' }
  const f = firefox.find((p) => p && existsSync(p))
  if (f) return { path: f, kind: 'firefox' }
  return null
}

// Chrome DevTools Protocol over the --remote-debugging-pipe file descriptors 3 and 4.
async function renderChromium(exe, url, profile) {
  const proc = launch(exe, ['--headless=new', `--user-data-dir=${profile}`, '--remote-debugging-pipe', '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--disable-sync', '--hide-scrollbars', 'about:blank'], ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'])
  const [, , , input, output] = proc.stdio
  let nextId = 0
  let buf = ''
  const pending = new Map()
  const waiters = []
  output.on('data', (chunk) => {
    buf += chunk.toString('utf8')
    let i
    while ((i = buf.indexOf('\0')) >= 0) {
      const msg = JSON.parse(buf.slice(0, i))
      buf = buf.slice(i + 1)
      if (msg.id && pending.has(msg.id)) {
        const { ok, ko } = pending.get(msg.id)
        pending.delete(msg.id)
        msg.error ? ko(new Error(`${msg.error.message}`)) : ok(msg.result)
      } else if (msg.method) {
        for (const w of waiters.splice(0)) w.method === msg.method ? w.ok(msg) : waiters.push(w)
      }
    }
  })
  const send = (method, params = {}, sessionId) =>
    new Promise((ok, ko) => {
      const id = ++nextId
      pending.set(id, { ok, ko })
      input.write(JSON.stringify({ id, method, params, sessionId }) + '\0')
    })
  const once = (method) => new Promise((ok) => waiters.push({ method, ok }))
  try {
    const { targetInfos } = await send('Target.getTargets')
    const page = targetInfos.find((t) => t.type === 'page')
    const { sessionId } = await send('Target.attachToTarget', { targetId: page.targetId, flatten: true })
    await send('Page.enable', {}, sessionId)
    await send('Emulation.setDeviceMetricsOverride', { width: VIEWPORT, height: VIEWPORT, deviceScaleFactor: scale, mobile: false }, sessionId)
    const loaded = once('Page.loadEventFired')
    await send('Page.navigate', { url }, sessionId)
    await loaded
    const { result } = await send('Runtime.evaluate', { expression: BOX, returnByValue: true }, sessionId)
    const box = JSON.parse(result.value)
    const { data } = await send('Page.captureScreenshot', { format: 'png', clip: { ...box, scale: 1 }, captureBeyondViewport: true }, sessionId)
    await send('Browser.close').catch(() => {})
    return Buffer.from(data, 'base64')
  } finally {
    proc.kill()
  }
}

// WebDriver BiDi over the WebSocket that Firefox prints to stderr.
async function renderFirefox(exe, url, profile) {
  writeFileSync(join(profile, 'user.js'), ['browser.shell.checkDefaultBrowser', 'datareporting.policy.dataSubmissionEnabled', 'toolkit.telemetry.reportingpolicy.firstRun', 'browser.aboutwelcome.enabled'].map((p) => `user_pref("${p}", false);`).join('\n'))
  const proc = launch(exe, ['--headless', '--no-remote', '--profile', profile, '--remote-debugging-port=0'], ['ignore', 'ignore', 'pipe'])
  try {
    const wsUrl = await new Promise((ok, ko) => {
      let err = ''
      proc.stderr.on('data', (chunk) => {
        err += chunk
        const m = err.match(/WebDriver BiDi listening on (ws:\/\/\S+)/)
        if (m) ok(m[1])
      })
      proc.on('exit', (code) => ko(new Error(`Firefox exited with code ${code}: ${err.trim()}`)))
    })
    const ws = new WebSocket(`${wsUrl}/session`)
    await new Promise((ok, ko) => {
      ws.onopen = ok
      ws.onerror = () => ko(new Error(`cannot connect to ${wsUrl}/session`))
    })
    let nextId = 0
    const pending = new Map()
    ws.onmessage = (ev) => {
      const msg = JSON.parse(ev.data)
      if (!pending.has(msg.id)) return
      const { ok, ko } = pending.get(msg.id)
      pending.delete(msg.id)
      msg.type === 'error' ? ko(new Error(`${msg.error}: ${msg.message}`)) : ok(msg.result)
    }
    const send = (method, params = {}) =>
      new Promise((ok, ko) => {
        const id = ++nextId
        pending.set(id, { ok, ko })
        ws.send(JSON.stringify({ id, method, params }))
      })
    await send('session.new', { capabilities: {} })
    const { context } = await send('browsingContext.create', { type: 'tab' })
    await send('browsingContext.setViewport', { context, viewport: { width: VIEWPORT, height: VIEWPORT }, devicePixelRatio: scale })
    await send('browsingContext.navigate', { context, url, wait: 'complete' })
    const { result } = await send('script.evaluate', { expression: BOX, target: { context }, awaitPromise: false })
    const box = JSON.parse(result.value)
    const { data } = await send('browsingContext.captureScreenshot', { context, origin: 'document', clip: { type: 'box', ...box } })
    await send('browser.close').catch(() => {})
    ws.close()
    return Buffer.from(data, 'base64')
  } finally {
    proc.kill()
  }
}

const { render } = await import(pathToFileURL(join(ROOT, 'vendor/pele/pele.js')).href)
const html = pageHtml(readFileSync(opts.input === '-' ? 0 : opts.input, 'utf8'))
const browser = findBrowser()
if (!browser) fail('no Chrome, Chromium, Edge, Brave, or Firefox found. Install one, or pass --browser <path>.')

work = mkdtempSync(join(tmpdir(), 'visualize-pr-'))
const timer = setTimeout(() => fail(`no result from ${browser.path} after ${TIMEOUT_MS / 1000} s`), TIMEOUT_MS)
try {
  const page = join(work, 'diagram.html')
  writeFileSync(page, html)
  const profile = mkdtempSync(join(work, 'profile-'))
  const render = browser.kind === 'firefox' ? renderFirefox : renderChromium
  const png = await render(browser.path, pathToFileURL(page).href, profile)
  writeFileSync(opts.output, png)
  console.log(resolve(opts.output))
} catch (e) {
  fail(e.message)
}
clearTimeout(timer)
rmSync(work, { recursive: true, force: true })
