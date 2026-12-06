import { useCallback } from 'react'
import { create } from 'zustand'

interface ServerClockState {
  /** server_time − Date.now(), in ms (docs/SPEC.md, section 5 "Синхронизация времени"). */
  offsetMs: number
}

const useServerClockStore = create<ServerClockState>()(() => ({ offsetMs: 0 }))

/** Update the offset from a `server_time` received on connect or in an event. */
export function syncServerTime(serverTime: string): void {
  const serverMs = Date.parse(serverTime)
  if (Number.isNaN(serverMs)) return
  useServerClockStore.setState({ offsetMs: serverMs - Date.now() })
}

export function resetServerClock(): void {
  useServerClockStore.setState({ offsetMs: 0 })
}

export function useServerClock() {
  const offsetMs = useServerClockStore((state) => state.offsetMs)
  const remainingMs = useCallback(
    (deadline: string) => Math.max(0, Date.parse(deadline) - (Date.now() + offsetMs)),
    [offsetMs],
  )
  return { offsetMs, remainingMs }
}
