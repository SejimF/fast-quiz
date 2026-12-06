import { act, renderHook } from '@testing-library/react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { syncServerTime, useServerClock, resetServerClock } from './useServerClock'

const LOCAL_NOW = Date.parse('2026-11-08T12:00:00.000Z')

describe('useServerClock', () => {
  beforeEach(() => {
    resetServerClock()
    vi.spyOn(Date, 'now').mockReturnValue(LOCAL_NOW)
  })

  it('stores offset = server_time - Date.now()', () => {
    const { result } = renderHook(() => useServerClock())

    act(() => {
      syncServerTime('2026-11-08T12:00:02.500Z')
    })

    expect(result.current.offsetMs).toBe(2500)
  })

  it('computes remaining time to deadline using the offset', () => {
    const { result } = renderHook(() => useServerClock())
    act(() => {
      // Server is 2 s ahead of the local clock.
      syncServerTime('2026-11-08T12:00:02.000Z')
    })

    // Server "now" is 12:00:02, deadline 12:00:10 -> 8 s left.
    expect(result.current.remainingMs('2026-11-08T12:00:10.000Z')).toBe(8000)
  })

  it('never returns negative remaining time', () => {
    const { result } = renderHook(() => useServerClock())

    expect(result.current.remainingMs('2026-11-08T11:59:00.000Z')).toBe(0)
  })
})
