import type { Register } from 'claude-code'

import { registerSessionsPane } from './sessions-pane.js'

export const register: Register = on => {
  registerSessionsPane(on)
}
