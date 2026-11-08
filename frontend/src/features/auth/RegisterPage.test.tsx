import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { beforeEach, describe, expect, it } from 'vitest'

import { useSession } from '../../stores/session'
import { apiError, authResponse, callsTo, json, mockApi, USER } from '../../test/mockApi'
import { RegisterPage } from './RegisterPage'

const REGISTER = 'POST /api/v1/auth/register'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/register', element: <RegisterPage /> },
      { path: '/', element: <p>Home page</p> },
    ],
    { initialEntries: ['/register'] },
  )
  render(<RouterProvider router={router} />)
  return router
}

async function fillValid() {
  await userEvent.type(screen.getByLabelText('Email'), 'alice@example.com')
  await userEvent.type(screen.getByLabelText('Имя пользователя'), 'alice')
  await userEvent.type(screen.getByLabelText('Отображаемое имя'), 'Alice')
  await userEvent.type(screen.getByLabelText('Пароль'), 's3cret-pass')
}

describe('RegisterPage', () => {
  beforeEach(() => {
    useSession.getState().reset()
  })

  it('validates fields on the client before sending', async () => {
    const fetchMock = mockApi({})
    renderPage()

    await userEvent.type(screen.getByLabelText('Имя пользователя'), 'a!')
    await userEvent.type(screen.getByLabelText('Пароль'), 'short')
    await userEvent.click(screen.getByRole('button', { name: 'Зарегистрироваться' }))

    expect(await screen.findByText('Введите корректный email')).toBeInTheDocument()
    expect(screen.getByText('3–32 символа: латиница, цифры и _')).toBeInTheDocument()
    expect(screen.getByText('Не короче 8 символов')).toBeInTheDocument()
    expect(callsTo(fetchMock, REGISTER)).toHaveLength(0)
  })

  it('shows backend errors next to the fields', async () => {
    mockApi({
      [REGISTER]: () =>
        apiError(422, 'VALIDATION_ERROR', 'Validation failed', {
          fields: { email: 'taken', username: 'taken' },
        }),
    })
    renderPage()

    await fillValid()
    await userEvent.click(screen.getByRole('button', { name: 'Зарегистрироваться' }))

    expect(await screen.findByText('Этот email уже зарегистрирован')).toBeInTheDocument()
    expect(screen.getByText('Это имя пользователя уже занято')).toBeInTheDocument()
    expect(screen.getByLabelText('Email')).toHaveAttribute('aria-invalid', 'true')
  })

  it('signs the user in and goes home on success', async () => {
    mockApi({ [REGISTER]: () => json(authResponse(), 201) })
    const router = renderPage()

    await fillValid()
    await userEvent.click(screen.getByRole('button', { name: 'Зарегистрироваться' }))

    expect(await screen.findByText('Home page')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/')
    expect(useSession.getState()).toMatchObject({ status: 'authenticated', user: USER })
  })
})
