import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'

import { useSession } from '../../stores/session'
import { apiError, authResponse, callsTo, json, mockApi, USER } from '../../test/mockApi'
import { LoginPage } from './LoginPage'

const LOGIN = 'POST /api/v1/auth/login'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/login', element: <LoginPage /> },
      { path: '/', element: <p>Home page</p> },
    ],
    { initialEntries: ['/login'] },
  )
  render(<RouterProvider router={router} />)
  return router
}

async function submit(login: string, password: string) {
  await userEvent.type(screen.getByLabelText('Email или имя пользователя'), login)
  await userEvent.type(screen.getByLabelText('Пароль'), password)
  await userEvent.click(screen.getByRole('button', { name: 'Войти' }))
}

describe('LoginPage', () => {
  beforeEach(() => {
    useSession.getState().reset()
  })

  it('requires both fields', async () => {
    const fetchMock = mockApi({})
    renderPage()

    await userEvent.click(screen.getByRole('button', { name: 'Войти' }))

    expect(await screen.findAllByText('Обязательное поле')).toHaveLength(2)
    expect(callsTo(fetchMock, LOGIN)).toHaveLength(0)
  })

  it('shows a form-level error for wrong credentials', async () => {
    mockApi({ [LOGIN]: () => apiError(401, 'UNAUTHORIZED', 'Invalid credentials') })
    renderPage()

    await submit('alice', 'wrong-pass')

    expect(await screen.findByRole('alert')).toHaveTextContent('Неверный логин или пароль')
    expect(useSession.getState().status).toBe('anonymous')
  })

  it('sends login and password and goes home on success', async () => {
    const fetchMock = mockApi({ [LOGIN]: () => json(authResponse()) })
    const router = renderPage()

    await submit('alice', 's3cret-pass')

    expect(await screen.findByText('Home page')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
    expect(useSession.getState()).toMatchObject({ status: 'authenticated', user: USER })
    const body = callsTo(fetchMock, LOGIN)[0]?.[1]?.body
    expect(typeof body).toBe('string')
    expect(JSON.parse(body as string)).toEqual({ login: 'alice', password: 's3cret-pass' })
  })
})
