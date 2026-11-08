import { vi } from 'vitest'

type Handler = (init: RequestInit) => Response | Promise<Response>

export function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

export function apiError(
  status: number,
  code: string,
  message = code,
  details: Record<string, unknown> = {},
): Response {
  return json({ error: { code, message, details } }, status)
}

/** Stub global fetch; routes are keyed by "METHOD path", e.g. "POST /api/v1/auth/login". */
export function mockApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn<typeof fetch>((input, init = {}) => {
    const key = `${(init.method ?? 'GET').toUpperCase()} ${urlOf(input)}`
    const handler = routes[key]
    if (!handler) return Promise.resolve(apiError(404, 'NOT_FOUND', `no mock for ${key}`))
    return Promise.resolve(handler(init))
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}

function urlOf(input: Parameters<typeof fetch>[0]): string {
  return typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
}

export function callsTo(fetchMock: ReturnType<typeof mockApi>, key: string) {
  return fetchMock.mock.calls.filter(
    ([input, init]) => `${(init?.method ?? 'GET').toUpperCase()} ${urlOf(input)}` === key,
  )
}

export const USER = {
  id: '01900000-0000-7000-8000-000000000001',
  email: 'alice@example.com',
  username: 'alice',
  display_name: 'Alice',
  created_at: '2026-11-08T12:00:00Z',
}

export function authResponse(accessToken = 'access-1') {
  return { user: USER, access_token: accessToken, token_type: 'bearer', expires_in: 900 }
}
