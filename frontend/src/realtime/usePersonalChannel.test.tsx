import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { act, renderHook } from '@testing-library/react'
import type { ReactNode } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useSession } from '../stores/session'
import { USER } from '../test/mockApi'
import { CentrifugeProvider } from './centrifuge'
import { FakeCentrifuge } from './fakeCentrifuge'
import { usePersonalChannel } from './usePersonalChannel'
import { resetServerClock, useServerClock } from './useServerClock'

const CHANNEL = `personal:#${USER.id}`

function setup(onEvent = vi.fn()) {
  const fake = new FakeCentrifuge()
  const queryClient = new QueryClient()
  const invalidate = vi.spyOn(queryClient, 'invalidateQueries')
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>
      <CentrifugeProvider client={fake.asClient()}>{children}</CentrifugeProvider>
    </QueryClientProvider>
  )
  const hook = renderHook(() => {
    usePersonalChannel(onEvent)
  }, { wrapper })
  const sub = fake.getSubscription(CHANNEL)
  if (!sub) throw new Error(`no subscription to ${CHANNEL}`)
  return { fake, sub, invalidate, onEvent, hook }
}

describe('usePersonalChannel', () => {
  beforeEach(() => {
    resetServerClock()
    useSession.getState().setSession(USER, 'access-1')
  })

  it('subscribes to the personal channel of the current user', () => {
    const { sub } = setup()

    expect(sub.subscribed).toBe(true)
  })

  it('invalidates the query cache when recovery failed', () => {
    const { sub, invalidate } = setup()

    act(() => {
      sub.emit('subscribed', { wasRecovering: true, recovered: false })
    })

    expect(invalidate).toHaveBeenCalledTimes(1)
  })

  it('keeps the cache when recovery succeeded or was not attempted', () => {
    const { sub, invalidate } = setup()

    act(() => {
      sub.emit('subscribed', { wasRecovering: true, recovered: true })
      sub.emit('subscribed', { wasRecovering: false, recovered: false })
    })

    expect(invalidate).not.toHaveBeenCalled()
  })

  it('passes events to the handler and syncs the server clock', () => {
    vi.spyOn(Date, 'now').mockReturnValue(Date.parse('2026-11-08T12:00:00.000Z'))
    const { sub, onEvent } = setup()
    const event = {
      type: 'debug.ping',
      seq: 1,
      server_time: '2026-11-08T12:00:01.000Z',
      data: {},
    }

    act(() => {
      sub.emit('publication', { data: event })
    })

    expect(onEvent).toHaveBeenCalledWith(event)
    const clock = renderHook(() => useServerClock())
    expect(clock.result.current.offsetMs).toBe(1000)
  })

  it('unsubscribes on unmount', () => {
    const { fake, sub, hook } = setup()

    hook.unmount()

    expect(sub.subscribed).toBe(false)
    expect(fake.getSubscription(CHANNEL)).toBeNull()
  })
})
