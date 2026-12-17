import { atom, read, update } from 'claude-code'
import type { EngineInterface, FsEntry, On } from 'claude-code'

import type { Agent, PendingTitle, Session, SessionId, Transcript } from '../types'

const PANE = 'jessstack-sessions'
const COMMAND = 'sessions'
const LIMIT = 20
const TAIL_BYTES = 65536
const FOCUS_BAR_COLUMNS = 1
const PANE_HEADER_ROWS = 1
const ROWS_PER_SESSION = 3
const ROW_KEY = 'session-'
const HIDDEN_KEY = 'sessions-pane-hidden'
const HIDDEN_LIMIT = 500

const sessionList = atom({ plugin: 'jessstack', key: 'sessions-pane-list' } as const, null, {
  shape: 'sessions-1',
})
const inAgentView = atom({ plugin: 'jessstack', key: 'sessions-pane-in-agent-view' } as const, false)
const pendingTitle = atom({ plugin: 'jessstack', key: 'sessions-pane-pending-title' } as const, null, {
  shape: 'pending-title-1',
})
const focusedRow = atom({ plugin: 'jessstack', key: 'sessions-pane-focused' } as const, null)
const armedSession = atom({ plugin: 'jessstack', key: 'sessions-pane-armed' } as const, null)

type TailInfo = { custom: string; ai: string; agentName: string; prompt: string; cwd: string }

type Scan = { list: Session[]; isAgentView: boolean }

type PaneOptions = { closeOnOpen: boolean }
let paneOptions: PaneOptions = { closeOnOpen: true }

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/

const isSessionId = (raw: string): raw is SessionId => UUID.test(raw)

const parseSessionId = (raw: string): SessionId => {
  if (!isSessionId(raw)) throw new Error(`jessstack: not a session ID: ${raw}`)
  return raw
}

const currentSession = async ($: EngineInterface): Promise<SessionId> => parseSessionId(await $.session.id())

const ownPid = async ($: EngineInterface): Promise<number | null> => {
  const pid = Number((await $.process.hookEnv()).CLAUDE_PID)
  return Number.isInteger(pid) ? pid : null
}

const isPaneOpen = async ($: EngineInterface): Promise<boolean> =>
  (await $.ui.panes()).some(pane => pane.id === PANE)

const parseHidden = (value: unknown): SessionId[] =>
  Array.isArray(value) ? value.filter((id): id is SessionId => typeof id === 'string' && isSessionId(id)) : []

const readHidden = async ($: EngineInterface): Promise<SessionId[]> => parseHidden(await $.store.get(HIDDEN_KEY))

const changeHidden = async ($: EngineInterface, change: (ids: SessionId[]) => SessionId[]) => {
  for (;;) {
    const held = await $.store.get(HIDDEN_KEY, { isVersioned: true })
    const next = change(parseHidden(held.value)).slice(-HIDDEN_LIMIT)
    if ((await $.store.set(HIDDEN_KEY, next, { ifVersion: held.version })).isSet) return
  }
}

const hide = ($: EngineInterface, id: SessionId) =>
  changeHidden($, ids => [...ids.filter(one => one !== id), id])

const unhide = async ($: EngineInterface, id: SessionId) => {
  if ((await readHidden($)).includes(id)) await changeHidden($, ids => ids.filter(one => one !== id))
}

const dirOf = (path: string): string => path.slice(0, path.lastIndexOf('/'))

const transcriptDirName = (path: string): string => path.replace(/[^A-Za-z0-9]/g, '-')

const isUnder = (path: string, root: string): boolean => path === root || path.startsWith(`${root}/`)

const readTail = (records: string[]): TailInfo => {
  const info: TailInfo = { custom: '', ai: '', agentName: '', prompt: '', cwd: '' }
  for (const record of records) {
    const rec = JSON.parse(record)
    if (rec.type === 'custom-title' && rec.customTitle) info.custom = rec.customTitle
    if (rec.type === 'ai-title' && rec.aiTitle) info.ai = rec.aiTitle
    if (rec.type === 'agent-name' && rec.agentName) info.agentName = rec.agentName
    if (rec.type === 'last-prompt' && rec.lastPrompt) info.prompt = rec.lastPrompt
    if (typeof rec.cwd === 'string') info.cwd = rec.cwd
  }
  return info
}

// The whole records in the last TAIL_BYTES of a transcript: Claude Code appends one JSON record per line.
const tailOf = async ($: EngineInterface, file: Transcript): Promise<string[]> => {
  const offset = Math.max(0, file.size - TAIL_BYTES)
  const text = await $.fs.read(file.path, { offset, length: file.size - offset })
  if (typeof text !== 'string') return []
  const lines = text.split('\n')
  if (offset > 0) lines.shift()
  lines.pop()
  return lines.filter(line => line !== '')
}

const listTranscripts = async ($: EngineInterface, dir: string): Promise<Transcript[]> =>
  (await $.fs.list(dir)).flatMap((f: FsEntry): Transcript[] => {
    const id = f.name.slice(0, -'.jsonl'.length)
    return f.kind === 'file' && f.name.endsWith('.jsonl') && isSessionId(id)
      ? [{ id, path: `${dir}/${f.name}`, mtimeMs: f.mtimeMs, size: f.size }]
      : []
  })

const newestRanUnder = async ($: EngineInterface, files: Transcript[], root: string): Promise<boolean> => {
  const newest = files.reduce((a, b) => (b.mtimeMs > a.mtimeMs ? b : a))
  return isUnder(readTail(await tailOf($, newest)).cwd, root)
}

const scanTranscripts = async (
  $: EngineInterface,
  projectsDir: string,
  ownDir: string,
  root: string,
): Promise<Transcript[]> => {
  const prefix = transcriptDirName(root)
  const dirs = (await $.fs.list(projectsDir))
    .filter((d: FsEntry) => d.kind === 'dir' && (d.name === prefix || d.name.startsWith(`${prefix}-`)))
    .map((d: FsEntry) => `${projectsDir}/${d.name}`)
  if (!dirs.includes(ownDir)) dirs.push(ownDir)
  const found: Transcript[] = []
  for (const dir of dirs) {
    const files = await listTranscripts($, dir)
    if (files.length === 0) continue
    const isProjectDir = dir === ownDir || dir === `${projectsDir}/${prefix}`
    if (!isProjectDir && !(await newestRanUnder($, files, root))) continue
    found.push(...files)
  }
  return found
}

const text = (o: object, key: string): string | null => {
  const value: unknown = Reflect.get(o, key)
  return typeof value === 'string' && value !== '' ? value : null
}

const toAgent = (row: unknown): Agent[] => {
  if (typeof row !== 'object' || row === null) return []
  const kind = Reflect.get(row, 'kind')
  const sessionId = text(row, 'sessionId')
  const cwd = text(row, 'cwd')
  if (kind !== 'background' && kind !== 'interactive') return []
  if (sessionId === null || !isSessionId(sessionId) || cwd === null) return []
  const pid: unknown = Reflect.get(row, 'pid')
  const startedAt: unknown = Reflect.get(row, 'startedAt')
  return [
    {
      kind,
      sessionId,
      agentId: text(row, 'id'),
      cwd,
      name: text(row, 'name'),
      state: text(row, 'state') ?? text(row, 'status'),
      pid: typeof pid === 'number' ? pid : null,
      startedAt: typeof startedAt === 'number' ? startedAt : 0,
    },
  ]
}

const readAgents = async ($: EngineInterface, root: string): Promise<Agent[]> => {
  try {
    const ran = await $.process.run(['claude', 'agents', '--json', '--all'], { timeoutMs: 15000 })
    if (ran.exitCode !== 0) {
      $.ui.toast(`jessstack: claude agents exited ${ran.exitCode}; background sessions are not listed`)
      return []
    }
    const parsed: unknown = JSON.parse(ran.stdout)
    return Array.isArray(parsed) ? parsed.flatMap(toAgent).filter(a => isUnder(a.cwd, root)) : []
  } catch (err) {
    $.ui.toast(`jessstack: background sessions are not listed: ${String(err)}`)
    return []
  }
}

const isAlive = (a: Agent): boolean => a.pid !== null

const isRunningBackgroundAgent = (a: Agent): boolean => a.kind === 'background' && isAlive(a)

const projectRoot = async ($: EngineInterface): Promise<string> =>
  (await $.session.repo())?.root ?? (await $.session.root())

const scan = async ($: EngineInterface, bound?: SessionId): Promise<Scan> => {
  const { transcriptPath } = await $.session.info()
  if (!transcriptPath) return { list: [], isAgentView: false }
  const current = bound ?? (await currentSession($))
  const root = await projectRoot($)
  const ownDir = dirOf(transcriptPath)
  const [transcripts, listed, hidden] = await Promise.all([
    scanTranscripts($, dirOf(ownDir), ownDir, root),
    readAgents($, root),
    readHidden($),
  ])
  const pid = await ownPid($)
  const agents = listed.filter(a => !(a.kind === 'interactive' && a.pid === pid && a.sessionId !== current))

  const byId = new Map<SessionId, { transcript: Transcript | null; agent: Agent | null; time: number }>()
  for (const t of transcripts) byId.set(t.id, { transcript: t, agent: null, time: t.mtimeMs })
  for (const a of agents) {
    const known = byId.get(a.sessionId)
    byId.set(a.sessionId, {
      transcript: known?.transcript ?? null,
      agent: a,
      time: Math.max(known?.time ?? 0, a.startedAt),
    })
  }

  for (const id of hidden) if (id !== current) byId.delete(id)

  const all = [...byId.entries()].sort((a, b) => b[1].time - a[1].time)
  const shown = all.slice(0, LIMIT)
  const own = all.find(([id]) => id === current)
  if (own && !shown.includes(own)) shown.unshift(own)

  const list: Session[] = []
  for (const [id, row] of shown) {
    const info = row.transcript ? readTail(await tailOf($, row.transcript)) : null
    const cwd = row.agent?.cwd ?? info?.cwd ?? ''
    list.push({
      id,
      label: info?.custom || row.agent?.name || info?.ai || info?.agentName || info?.prompt || '(untitled)',
      transcriptTitle: info?.custom || info?.ai || null,
      time: row.time,
      transcript: row.transcript,
      agent: row.agent,
      worktree: cwd && cwd !== root && isUnder(cwd, root) ? cwd.slice(cwd.lastIndexOf('/') + 1) : null,
    })
  }
  return { list, isAgentView: agents.some(a => isRunningBackgroundAgent(a) && a.sessionId === current) }
}

const store = async ($: EngineInterface, scanned: Scan) => {
  await update($, sessionList, () => scanned.list)
  await update($, inAgentView, () => scanned.isAgentView)
}

const rescan = async ($: EngineInterface, bound?: SessionId) => store($, await scan($, bound))

const isRunningBackground = (s: Session): boolean => s.agent !== null && isRunningBackgroundAgent(s.agent)

const isOtherTerminal = (s: Session): boolean => s.agent?.kind === 'interactive'

const isEmptyBackground = (s: Session): boolean => s.agent?.kind === 'background' && s.transcript === null

const statusOf = (s: Session): string => {
  if (isOtherTerminal(s)) return 'open in another terminal'
  if (s.agent?.kind === 'background') {
    const state = `bg ${s.agent.state ?? 'unknown'}`
    if (isRunningBackground(s)) return `${state}${isEmptyBackground(s) ? ' · empty' : ''} · ← agent view`
    return isEmptyBackground(s) ? `${state} · empty, nothing to open` : state
  }
  return 'saved'
}

const canRemove = (s: Session, current: SessionId): boolean => s.id !== current && !isOtherTerminal(s)

const canOpen = (s: Session, current: SessionId): boolean =>
  canRemove(s, current) && (isRunningBackground(s) || !isEmptyBackground(s))

const rowKey = (id: SessionId): string => `${ROW_KEY}${id}`

const sessionOfRow = (element: string | undefined): SessionId | null => {
  const id = element?.startsWith(ROW_KEY) ? element.slice(ROW_KEY.length) : ''
  return isSessionId(id) ? id : null
}

const AGENT_VIEW_NOTE =
  'This session runs in agent view. Opening a session here would put it in this agent view row ' +
  'under the current name. To switch, press ← on an empty prompt and select a session in agent view.'

const isWide = (code: number): boolean =>
  (code >= 0x1100 && code <= 0x115f) ||
  (code >= 0x2e80 && code <= 0xa4cf) ||
  (code >= 0xac00 && code <= 0xd7a3) ||
  (code >= 0xf900 && code <= 0xfaff) ||
  (code >= 0xfe30 && code <= 0xfe4f) ||
  (code >= 0xff00 && code <= 0xff60) ||
  (code >= 0xffe0 && code <= 0xffe6) ||
  (code >= 0x1f300 && code <= 0x1faff) ||
  (code >= 0x20000 && code <= 0x3fffd)

const columnsOf = (line: string): number => {
  let width = 0
  for (const char of line) width += isWide(char.codePointAt(0) ?? 0) ? 2 : 1
  return width
}

const ageOf = (time: number, now: number): string => {
  const minutes = Math.floor((now - time) / 60000)
  if (minutes < 1) return 'now'
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}d`
  return `${Math.floor(days / 30)}mo`
}

const detailOf = (s: Session, current: SessionId, now: number): string =>
  [s.id === current ? 'current' : statusOf(s), ageOf(s.time, now), s.id.slice(0, 8), s.worktree]
    .filter(Boolean)
    .join(' · ')

const paneColumns = (list: Session[], current: SessionId, now: number): number =>
  Math.max(0, ...list.flatMap(s => [columnsOf(s.label), columnsOf(detailOf(s, current, now))])) + FOCUS_BAR_COLUMNS

const clearPendingTitle = ($: EngineInterface) => update($, pendingTitle, () => null)

const open = async ($: EngineInterface, s: Session) => {
  if (await read($, inAgentView)) {
    $.ui.toast(AGENT_VIEW_NOTE)
    return
  }
  if (isRunningBackground(s)) {
    $.ui.toast(`"${s.label}" runs in the background. Press ← on an empty prompt and select it in agent view.`)
    return
  }
  const title = s.transcriptTitle
  await update($, pendingTitle, () => (title === null ? null : { id: s.id, title }))
  try {
    const result = await $.session.load({ id: s.id })
    if (result.id === undefined) {
      await clearPendingTitle($)
      $.ui.toast(`Session not opened: ${result.skip}`)
      return
    }
    $.ui.toast(`Opened "${s.label}" (${s.id.slice(0, 8)})`)
    if (paneOptions.closeOnOpen) await $.ui.close({ id: PANE })
    else await rescan($, parseSessionId(result.id))
  } catch (err) {
    await clearPendingTitle($)
    $.ui.toast(`Session not opened: ${String(err)}`)
  }
}

const remove = async ($: EngineInterface, s: Session) => {
  await update($, armedSession, () => null)
  if (s.agent?.kind === 'background') {
    const ran = await $.process.run(['claude', 'rm', s.agent.agentId ?? s.id], { timeoutMs: 30000 })
    if (ran.exitCode !== 0) {
      $.ui.toast(`"${s.label}" not removed: ${(ran.stderr || ran.stdout).trim()}`)
      return
    }
  }
  await hide($, s.id)
  $.ui.toast(`Removed "${s.label}" from the list. /resume still lists it.`)
  await rescan($)
}

const pressRow = async ($: EngineInterface, s: Session, current: SessionId) => {
  if (canOpen(s, current)) await open($, s)
  else $.ui.toast(`"${s.label}" has nothing to open. Press r, then x, to remove it.`)
}

// A ui.key hook that takes longer than 50 ms lets the key go on, so slow work runs after it returns.
const afterKey = ($: EngineInterface, work: Promise<unknown>) => {
  work.catch(err => $.ui.toast(`jessstack: ${String(err)}`))
}

const armFocused = async ($: EngineInterface) => {
  const focusedId = await read($, focusedRow)
  const focused = ((await read($, sessionList)) ?? []).find(s => s.id === focusedId)
  const current = await currentSession($)
  await update($, armedSession, () => (focused && canRemove(focused, current) ? focused.id : null))
}

const removeArmed = async ($: EngineInterface, armed: SessionId) => {
  const target = ((await read($, sessionList)) ?? []).find(s => s.id === armed)
  if (target) await remove($, target)
  else await update($, armedSession, () => null)
}

const titleToSet = (pending: PendingTitle | null, sessionId: string, shown: string | undefined): string | null =>
  pending !== null && pending.id === sessionId && pending.title !== shown ? pending.title : null

const withTitle = async <R extends object>(
  $: EngineInterface,
  result: R,
  sessionId: string,
  shown: string | undefined,
) => {
  const pending = await read($, pendingTitle)
  const sessionTitle = titleToSet(pending, sessionId, shown)
  if (sessionTitle !== null) return { ...result, sessionTitle }
  if (pending !== null) await clearPendingTitle($)
  return result
}

export const registerSessionsPane = (on: On, options: PaneOptions) => {
  paneOptions = options
  on('session.start', async ($, e, next) => {
    try {
      await $.command.register({
        name: COMMAND,
        description: "Open a pane that lists this project's sessions",
      })
    } catch (err) {
      $.ui.toast(`jessstack: /${COMMAND} not registered: ${String(err)}`)
    }
    if ((await read($, sessionList)) === null && (await isPaneOpen($))) await rescan($)
    return next(e)
  })

  on('command.run', { command: COMMAND }, async $ => {
    if (await isPaneOpen($)) {
      await $.ui.close({ id: PANE })
      return {}
    }
    const scanned = await scan($)
    await store($, scanned)
    await $.ui.open({
      id: PANE,
      title: 'Sessions',
      focus: true,
      closeOnEscape: true,
      columns: paneColumns(scanned.list, await currentSession($), Date.now()),
    })
    return {}
  }).catch(($, e, next) => ({
    text: `jessstack: /${COMMAND} failed: ${next.error.message ?? next.error.kind}`,
  }))

  on('session.load', async ($, e, next) => {
    const result = await next(e)
    if (result.id !== undefined) {
      const id = parseSessionId(result.id)
      await unhide($, id)
      if (await isPaneOpen($)) await rescan($, id)
    }
    return result
  }).catch(($, e, next) => next(e))

  on('classic.SessionStart', async ($, e, next) => {
    const id = parseSessionId(e.session_id)
    await unhide($, id)
    if (await isPaneOpen($)) await rescan($, id)
    const result = await next(e)
    return e.source === 'resume' ? withTitle($, result, e.session_id, e.session_title) : result
  }).catch(($, e, next) => (next.called ? {} : next(e)))

  on('classic.UserPromptSubmit', async ($, e, next) =>
    withTitle($, await next(e), e.session_id, e.session_title),
  ).catch(($, e, next) => (next.called ? {} : next(e)))

  on('ui.focus', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    const result = await next(e)
    await update($, focusedRow, () => sessionOfRow(e.element))
    await update($, armedSession, () => null)
    return result
  }).catch(($, e, next) => next(e))

  on('ui.key', { component: 'Pane', requestId: PANE }, async ($, e, next) => {
    if (e.key === 'left') return {}
    const isPlain = !e.ctrl && !e.meta
    if (isPlain && e.key === 'r') {
      afterKey($, armFocused($))
      return {}
    }
    const armed = await read($, armedSession)
    if (armed === null) return next(e)
    if (isPlain && e.key === 'x') {
      afterKey($, removeArmed($, armed))
      return {}
    }
    afterKey($, update($, armedSession, () => null))
    return next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const list = await read($, sessionList)
    if (list === null) return <Text dimColor>Reading sessions…</Text>
    const current = await currentSession($)
    const armed = await read($, armedSession)
    const now = Date.now()
    const room = Math.max(1, Math.floor(((e.viewport?.rows ?? 24) - PANE_HEADER_ROWS) / ROWS_PER_SESSION))
    const shown = list.slice(0, room)
    const firstAction = shown.find(s => canOpen(s, current))?.id

    return (
      <Box flexDirection="column" gap={1}>
        {list.length === 0 && <Text dimColor>No sessions in this project.</Text>}
        {shown.map(s =>
          !canRemove(s, current) ? (
            <Box key={`row-${s.id}`} flexDirection="column" paddingLeft={FOCUS_BAR_COLUMNS}>
              <Text bold={s.id === current} dimColor={s.id !== current} wrap="truncate-end">
                {s.label}
              </Text>
              <Text dimColor>{detailOf(s, current, now)}</Text>
            </Box>
          ) : (
            <Button
              key={rowKey(s.id)}
              plain
              {...(s.id === firstAction ? { autoFocus: true as const } : {})}
              onPress={() => pressRow($, s, current)}
            >
              <Box flexDirection="column">
                <Text wrap="truncate-end" dimColor={!canOpen(s, current)}>
                  {s.label}
                </Text>
                {s.id === armed ? (
                  <Text color="warning">x removes it · any other key cancels</Text>
                ) : (
                  <Text dimColor>{detailOf(s, current, now)}</Text>
                )}
              </Box>
            </Button>
          ),
        )}
      </Box>
    )
  })
}
