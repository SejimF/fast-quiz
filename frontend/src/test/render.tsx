import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render } from '@testing-library/react'
import type { ReactElement } from 'react'
import { createMemoryRouter, RouterProvider, type RouteObject } from 'react-router'

import { useSession } from '../stores/session'
import { USER } from './mockApi'

/** Render routes with a fresh QueryClient and a signed-in session. */
export function renderRoutes(routes: RouteObject[], initialPath: string) {
  useSession.getState().setSession(USER, 'access-1')
  const queryClient = new QueryClient({
    defaultOptions: { queries: { retry: false }, mutations: { retry: false } },
  })
  const router = createMemoryRouter(routes, { initialEntries: [initialPath] })
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  )
  return router
}

export function renderPage(element: ReactElement, path = '/') {
  return renderRoutes([{ path, element }], path)
}
