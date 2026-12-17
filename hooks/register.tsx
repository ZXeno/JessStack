import type { Register } from 'claude-code'

import { registerSessionsPane } from './sessions-pane.js'

export const register: Register = (on, options) => {
  registerSessionsPane(on, { closeOnOpen: options.sessions_pane_close_on_open !== false })
}
