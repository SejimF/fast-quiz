import { screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { callsTo, json, mockApi } from '../../test/mockApi'
import { renderRoutes } from '../../test/render'
import { QUIZ_ID, quiz } from '../quizzes/fixtures'
import { HomePage } from './HomePage'

const CARD = {
  id: QUIZ_ID,
  title: 'История',
  description: null,
  question_count: 3,
  updated_at: '2026-11-08T12:00:00Z',
}

function renderHome() {
  return renderRoutes(
    [
      { path: '/', element: <HomePage /> },
      { path: '/quizzes/:id/edit', element: <p>editor</p> },
    ],
    '/',
  )
}

describe('HomePage', () => {
  it('lists my quizzes with links to the editor', async () => {
    mockApi({ 'GET /api/v1/quizzes': () => json([CARD]) })
    renderHome()

    const link = await screen.findByRole('link', { name: 'История' })
    expect(link).toHaveAttribute('href', `/quizzes/${QUIZ_ID}/edit`)
    expect(screen.getByText('Вопросов: 3')).toBeInTheDocument()
  })

  it('shows an empty state', async () => {
    mockApi({ 'GET /api/v1/quizzes': () => json([]) })
    renderHome()

    expect(await screen.findByText('Тестов пока нет')).toBeInTheDocument()
  })

  it('creates a quiz and opens the editor', async () => {
    const fetchMock = mockApi({
      'GET /api/v1/quizzes': () => json([]),
      'POST /api/v1/quizzes': () => json(quiz({ questions: [] }), 201),
    })
    const router = renderHome()
    await screen.findByText('Тестов пока нет')

    await userEvent.click(screen.getByRole('button', { name: 'Создать тест' }))

    await screen.findByText('editor')
    expect(router.state.location.pathname).toBe(`/quizzes/${QUIZ_ID}/edit`)
    const [, init] = callsTo(fetchMock, 'POST /api/v1/quizzes')[0] ?? []
    expect(JSON.parse(init?.body as string)).toEqual({ title: 'Новый тест' })
  })
})
