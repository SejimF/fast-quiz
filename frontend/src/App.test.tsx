import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { App } from './App'

function stubFetch(impl: () => Promise<Response>) {
  const fetchMock = vi.fn<typeof fetch>(impl)
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

describe('App start page', () => {
  it('shows backend status ok when /healthz responds 200', async () => {
    const fetchMock = stubFetch(() =>
      Promise.resolve(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )

    render(<App />)

    expect(await screen.findByText(/бэкенд: ok/i)).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledWith(expect.stringMatching(/\/healthz$/), expect.anything())
  })

  it('requests health through the same origin so the dev proxy can forward it', async () => {
    const fetchMock = stubFetch(() =>
      Promise.resolve(new Response(JSON.stringify({ status: 'ok' }), { status: 200 })),
    )

    render(<App />)

    await screen.findByText(/бэкенд: ok/i)
    expect(fetchMock).toHaveBeenCalledWith('/healthz', expect.anything())
  })

  it('shows backend unavailable when the request fails', async () => {
    stubFetch(() => Promise.reject(new TypeError('Failed to fetch')))

    render(<App />)

    expect(await screen.findByText(/бэкенд недоступен/i)).toBeInTheDocument()
  })

  it('shows backend unavailable on non-2xx response', async () => {
    stubFetch(() => Promise.resolve(new Response('', { status: 500 })))

    render(<App />)

    expect(await screen.findByText(/бэкенд недоступен/i)).toBeInTheDocument()
  })
})
