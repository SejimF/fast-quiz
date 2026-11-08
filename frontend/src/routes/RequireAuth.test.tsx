import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'

import { HomePage } from '../features/home/HomePage'
import { useSession } from '../stores/session'
import { apiError, authResponse, callsTo, mockApi, USER } from '../test/mockApi'
import { RequireAuth } from './RequireAuth'

const REFRESH = 'POST /api/v1/auth/refresh'
const LOGOUT = 'POST /api/v1/auth/logout'

function renderAt(path: string) {
  const router = createMemoryRouter(
    [
      { path: '/login', element: <p>Login page</p> },
      { element: <RequireAuth />, children: [{ path: '/', element: <HomePage /> }] },
    ],
    { initialEntries: [path] },
  )
  // HomePage loads data with TanStack Query, as in App.
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

describe('RequireAuth', () => {
  beforeEach(() => {
    useSession.getState().reset()
  })

  it('redirects to /login when there is no session and refresh fails', async () => {
    mockApi({ [REFRESH]: () => apiError(401, 'UNAUTHORIZED') })

    const router = renderAt('/')

    expect(await screen.findByText('Login page')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/login')
  })

  it('restores the session with refresh after a page reload', async () => {
    const fetchMock = mockApi({ [REFRESH]: () => Response.json(authResponse()) })

    renderAt('/')

    expect(await screen.findByText(/Alice/)).toBeInTheDocument()
    expect(callsTo(fetchMock, REFRESH)).toHaveLength(1)
    expect(useSession.getState()).toMatchObject({ status: 'authenticated', user: USER })
  })

  it('does not call refresh when the session is already known', async () => {
    useSession.getState().setSession(USER, 'access-1')
    const fetchMock = mockApi({})

    renderAt('/')

    expect(await screen.findByText(/Alice/)).toBeInTheDocument()
    expect(callsTo(fetchMock, REFRESH)).toHaveLength(0)
  })

  it('logs out: revokes the refresh token, clears the session, goes to /login', async () => {
    useSession.getState().setSession(USER, 'access-1')
    const fetchMock = mockApi({ [LOGOUT]: () => new Response(null, { status: 204 }) })
    const router = renderAt('/')

    await userEvent.click(await screen.findByRole('button', { name: 'Выйти' }))

    expect(await screen.findByText('Login page')).toBeInTheDocument()
    expect(callsTo(fetchMock, LOGOUT)).toHaveLength(1)
    expect(useSession.getState()).toMatchObject({ status: 'anonymous', user: null })
    expect(router.state.location.pathname).toBe('/login')
  })
})
