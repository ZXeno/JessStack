import type { EngineInterface, FsEntry, On } from 'claude-code'

const PANE = 'jessstack-sessions'
const COMMAND = 'sessions'
const LIMIT = 20
const TAIL_BYTES = 65536

type Session = { id: string; label: string; mtimeMs: number }

// null until the pane first draws, so a session that never opens the pane reads no files.
let sessions: Session[] | null = null

const labelOf = (tail: string): string => {
  let custom = ''
  let ai = ''
  let prompt = ''
  for (const line of tail.split('\n')) {
    if (!line.startsWith('{')) continue
    try {
      const rec = JSON.parse(line)
      if (rec.type === 'custom-title' && rec.customTitle) custom = rec.customTitle
      if (rec.type === 'ai-title' && rec.aiTitle) ai = rec.aiTitle
      if (rec.type === 'last-prompt' && rec.lastPrompt) prompt = rec.lastPrompt
    } catch {
      // A tail read starts mid-record, so its first line does not parse.
    }
  }
  return custom || ai || prompt || '(untitled)'
}

const ageOf = (mtimeMs: number, now: number): string => {
  const minutes = Math.floor((now - mtimeMs) / 60000)
  if (minutes < 1) return 'now'
  if (minutes < 60) return `${minutes}m`
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}d`
  return `${Math.floor(days / 30)}mo`
}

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

const columnsOf = (text: string): number => {
  let width = 0
  for (const char of text) width += isWide(char.codePointAt(0) ?? 0) ? 2 : 1
  return width
}

// The widest title, plus the column a card Button keeps for its focus bar.
// Claude Code clamps the request to between 24 columns and 45% of the terminal.
const paneColumns = (list: Session[]): number =>
  Math.max(0, ...list.map(s => columnsOf(s.label))) + 1

const scan = async ($: EngineInterface): Promise<Session[]> => {
  const { transcriptPath } = await $.session.info()
  if (!transcriptPath) return []
  const current = await $.session.id()
  const dir = transcriptPath.slice(0, transcriptPath.lastIndexOf('/'))
  const files = (await $.fs.list(dir))
    .filter((f: FsEntry) => f.kind === 'file' && f.name.endsWith('.jsonl'))
    .map((f: FsEntry) => ({ id: f.name.slice(0, -'.jsonl'.length), mtimeMs: f.mtimeMs, size: f.size }))
    .sort((a, b) => b.mtimeMs - a.mtimeMs)
  const shown = files.slice(0, LIMIT)
  const own = files.find(f => f.id === current)
  if (own && !shown.includes(own)) shown.unshift(own)
  const found: Session[] = []
  for (const f of shown) {
    const offset = Math.max(0, f.size - TAIL_BYTES)
    const tail = await $.fs.read(`${dir}/${f.id}.jsonl`, { offset, length: f.size - offset })
    found.push({ id: f.id, label: labelOf(tail as string), mtimeMs: f.mtimeMs })
  }
  return found
}

const open = async ($: EngineInterface, id: string) => {
  try {
    const result = await $.session.load({ id })
    if (result.skip) $.ui.toast(`Session not opened: ${result.skip}`)
  } catch (err) {
    $.ui.toast(`Session not opened: ${String(err)}`)
  }
}

export const registerSessionsPane = (on: On) => {
  on('session.start', async ($, e, next) => {
    try {
      await $.command.register({
        name: COMMAND,
        description: "Open a pane that lists this project's sessions",
      })
    } catch (err) {
      $.ui.toast(`jessstack: /${COMMAND} not registered: ${String(err)}`)
    }
    return next(e)
  })

  on('command.run', { command: COMMAND }, async $ => {
    if ((await $.ui.panes()).some(pane => pane.id === PANE)) {
      await $.ui.close({ id: PANE })
      return {}
    }
    sessions = await scan($)
    await $.ui.open({
      id: PANE,
      title: 'Sessions',
      focus: true,
      closeOnEscape: true,
      columns: paneColumns(sessions),
    })
    return {}
  }).catch(($, e, next) => ({
    text: `jessstack: /${COMMAND} failed: ${next.error.message ?? next.error.kind}`,
  }))

  // Any swap (this pane, a typed /resume, /clear, /branch) changes which session is current.
  on('session.load', async ($, e, next) => {
    const result = await next(e)
    if (sessions !== null) {
      sessions = await scan($)
      $.ui.invalidate('ui.render')
    }
    return result
  }).catch(($, e, next) => next(e))

  // Left does nothing while this pane holds the keyboard.
  on('ui.key', { component: 'Pane', requestId: PANE, key: 'left' }, () => ({}))

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    if (sessions === null) sessions = await scan($)
    const current = await $.session.id()
    const now = Date.now()
    // Each session takes two rows and a blank row after it. Up and Down move
    // between buttons only while every session fits in the pane.
    const room = Math.max(1, Math.floor(((e.viewport?.rows ?? 24) - 1) / 3))
    const shown = sessions.slice(0, room)
    const firstOther = shown.find(s => s.id !== current)?.id

    return (
      <Box flexDirection="column" gap={1}>
        {sessions.length === 0 && <Text dimColor>No sessions in this project.</Text>}
        {shown.map(s =>
          s.id === current ? (
            // paddingLeft matches the column a card Button keeps for its focus bar.
            <Box flexDirection="column" paddingLeft={1}>
              <Text bold wrap="truncate-end">{s.label}</Text>
              <Text dimColor>current · {s.id.slice(0, 8)}</Text>
            </Box>
          ) : (
            <Button
              key={`open-${s.id}`}
              plain
              {...(s.id === firstOther ? { autoFocus: true as const } : {})}
              onPress={() => open($, s.id)}
            >
              <Box flexDirection="column">
                <Text wrap="truncate-end">{s.label}</Text>
                <Text dimColor>
                  {ageOf(s.mtimeMs, now)} · {s.id.slice(0, 8)}
                </Text>
              </Box>
            </Button>
          ),
        )}
      </Box>
    )
  })
}
