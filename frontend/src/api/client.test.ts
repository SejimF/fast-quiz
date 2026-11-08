import { beforeEach, describe, expect, it } from 'vitest'

import { useSession } from '../stores/session'
import { apiError, authResponse, callsTo, json, mockApi, USER } from '../test/mockApi'
import { ApiError, apiFetch } from './client'

const ME = 'GET /api/v1/users/me'
const REFRESH = 'POST /api/v1/auth/refresh'

function authHeader(init: RequestInit | undefined): string | null {
  return new Headers(init?.headers).get('Authorization')
}

describe('apiFetch', () => {
  beforeEach(() => {
    useSession.getState().clear()
  })

  it('sends the access token from the session', async () => {
    useSession.getState().setSession(USER, 'access-1')
    const fetchMock = mockApi({ [ME]: () => json(USER) })

    await expect(apiFetch('/users/me')).resolves.toEqual(USER)

    expect(authHeader(callsTo(fetchMock, ME)[0]?.[1])).toBe('Bearer access-1')
  })

  it('refreshes once on 401 and retries with the new token', async () => {
    useSession.getState().setSession(USER, 'expired')
    const fetchMock = mockApi({
      [ME]: (init) =>
        authHeader(init) === 'Bearer access-2' ? json(USER) : apiError(401, 'UNAUTHORIZED'),
      [REFRESH]: () => json(authResponse('access-2')),
    })

    await expect(apiFetch('/users/me')).resolves.toEqual(USER)

    expect(callsTo(fetchMock, REFRESH)).toHaveLength(1)
    expect(useSession.getState().accessToken).toBe('access-2')
  })

  it('shares one refresh between concurrent 401 responses', async () => {
    useSession.getState().setSession(USER, 'expired')
    const fetchMock = mockApi({
      [ME]: (init) =>
        authHeader(init) === 'Bearer access-2' ? json(USER) : apiError(401, 'UNAUTHORIZED'),
      [REFRESH]: () => json(authResponse('access-2')),
    })

    await Promise.all([apiFetch('/users/me'), apiFetch('/users/me'), apiFetch('/users/me')])

    expect(callsTo(fetchMock, REFRESH)).toHaveLength(1)
  })

  it('clears the session when refresh fails', async () => {
    useSession.getState().setSession(USER, 'expired')
    mockApi({
      [ME]: () => apiError(401, 'UNAUTHORIZED'),
      [REFRESH]: () => apiError(401, 'UNAUTHORIZED'),
    })

    await expect(apiFetch('/users/me')).rejects.toMatchObject({ status: 401 })

    expect(useSession.getState()).toMatchObject({ user: null, status: 'anonymous' })
  })

  it('turns the unified error body into ApiError with field messages', async () => {
    mockApi({
      'POST /api/v1/auth/register': () =>
        apiError(422, 'VALIDATION_ERROR', 'Validation failed', { fields: { email: 'taken' } }),
    })

    const error: unknown = await apiFetch('/auth/register', { method: 'POST', body: {} }).catch(
      (e: unknown) => e,
    )

    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      status: 422,
      code: 'VALIDATION_ERROR',
      fields: { email: 'taken' },
    })
  })
})
