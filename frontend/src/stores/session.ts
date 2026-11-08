import { create } from 'zustand'

export interface User {
  id: string
  email: string
  username: string
  display_name: string
  created_at: string
}

/** unknown: not checked yet (page just loaded); the refresh cookie may still restore it. */
export type SessionStatus = 'unknown' | 'authenticated' | 'anonymous'

interface SessionState {
  user: User | null
  /** Kept only in memory, never in localStorage (docs/SPEC.md, section 8). */
  accessToken: string | null
  status: SessionStatus
  setSession: (user: User, accessToken: string) => void
  clear: () => void
  reset: () => void
}

export const useSession = create<SessionState>()((set) => ({
  user: null,
  accessToken: null,
  status: 'unknown',
  setSession: (user, accessToken) => {
    set({ user, accessToken, status: 'authenticated' })
  },
  clear: () => {
    set({ user: null, accessToken: null, status: 'anonymous' })
  },
  reset: () => {
    set({ user: null, accessToken: null, status: 'unknown' })
  },
}))
