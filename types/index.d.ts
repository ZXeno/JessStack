export type SessionId = string & { readonly brand: 'SessionId' }

export type Transcript = { id: SessionId; path: string; mtimeMs: number; size: number }

export type Agent = {
  kind: 'background' | 'interactive'
  sessionId: SessionId
  agentId: string | null
  cwd: string
  name: string | null
  state: string | null
  pid: number | null
  startedAt: number
}

export type Session = {
  id: SessionId
  label: string
  transcriptTitle: string | null
  time: number
  transcript: Transcript | null
  agent: Agent | null
  worktree: string | null
}

export type PendingTitle = { id: SessionId; title: string }

declare module 'claude-code' {
  interface PluginState {
    jessstack: {
      'sessions-pane-list': Shaped<Session[] | null>
      'sessions-pane-in-agent-view': boolean
      'sessions-pane-pending-title': Shaped<PendingTitle | null>
      'sessions-pane-focused': SessionId | null
      'sessions-pane-armed': SessionId | null
    }
  }
}
