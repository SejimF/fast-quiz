import { render } from '@testing-library/react'
import { Centrifuge } from 'centrifuge'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import { useSession } from '../stores/session'
import { callsTo, json, mockApi, USER } from '../test/mockApi'
import { CentrifugeProvider } from './centrifuge'
import { useCentrifuge } from './centrifugeContext'

vi.mock('centrifuge', () => ({
  Centrifuge: vi.fn(function (this: Record<string, unknown>) {
    this.connect = vi.fn()
    this.disconnect = vi.fn()
  }),
}))

const TOKEN_KEY = 'GET /api/v1/auth/centrifugo-token'

function Probe({ onClient }: { onClient: (client: unknown) => void }) {
  onClient(useCentrifuge())
  return null
}

describe('CentrifugeProvider / useCentrifuge', () => {
  beforeEach(() => {
    vi.mocked(Centrifuge).mockClear()
    useSession.getState().setSession(USER, 'access-1')
  })

  it('creates one client per app and shares it', () => {
    const seen: unknown[] = []
    const ui = (
      <CentrifugeProvider>
        <Probe onClient={(c) => seen.push(c)} />
        <Probe onClient={(c) => seen.push(c)} />
      </CentrifugeProvider>
    )
    const { rerender } = render(ui)
    rerender(ui)

    expect(Centrifuge).toHaveBeenCalledTimes(1)
    expect(new Set(seen).size).toBe(1)
  })

  it('gets the connection token from /auth/centrifugo-token via getToken', async () => {
    const fetchMock = mockApi({ [TOKEN_KEY]: () => json({ token: 'cf-jwt' }) })
    render(<CentrifugeProvider>{null}</CentrifugeProvider>)

    const options = vi.mocked(Centrifuge).mock.calls[0]?.[1]
    const token = await options?.getToken?.({})

    expect(token).toBe('cf-jwt')
    expect(callsTo(fetchMock, TOKEN_KEY)).toHaveLength(1)
  })

  it('requests a fresh token on every getToken call (token expired mid-connection)', async () => {
    let n = 0
    mockApi({ [TOKEN_KEY]: () => json({ token: `cf-${++n}` }) })
    render(<CentrifugeProvider>{null}</CentrifugeProvider>)
    const getToken = vi.mocked(Centrifuge).mock.calls[0]?.[1]?.getToken

    expect(await getToken?.({})).toBe('cf-1')
    expect(await getToken?.({})).toBe('cf-2')
  })
})
