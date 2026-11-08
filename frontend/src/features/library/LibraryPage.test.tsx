import { act, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { useSession } from '../../stores/session'
import { callsTo, json, mockApi } from '../../test/mockApi'
import { renderRoutes } from '../../test/render'
import { CATEGORY, question } from '../questions/fixtures'
import { publicQuestion } from './fixtures'

import { LibraryPage } from './LibraryPage'

const LIBRARY_PATH = '/api/v1/library/questions'
const Q = publicQuestion()
const COPY = `POST ${LIBRARY_PATH}/${Q.id}/copy`
const QUIZ_ID = '01900000-0000-7000-8000-0000000000d1'
const QUIZ_CARD = {
  id: QUIZ_ID,
  title: 'SQL',
  description: null,
  question_count: 2,
  updated_at: '2026-11-08T12:00:00Z',
}

/** Library pages are answered by `pages(url)` whatever the query string; the rest by exact key. */
function stubApi(pages: (url: string) => Response = () => json({ items: [Q], next_cursor: null })) {
  const fetchMock = mockApi({
    'GET /api/v1/categories': () => json([CATEGORY]),
    'GET /api/v1/quizzes': () => json([QUIZ_CARD]),
    [COPY]: () => json(question({ id: 'copy-1' })),
  })
  const routes = fetchMock.getMockImplementation()
  fetchMock.mockImplementation((input, init) => {
    const url = urlOf(input)
    if (url.startsWith(`${LIBRARY_PATH}?`) || url === LIBRARY_PATH) {
      return Promise.resolve(pages(url))
    }
    return routes ? routes(input, init) : Promise.reject(new Error('no routes'))
  })
  return fetchMock
}

function libraryUrls(fetchMock: ReturnType<typeof mockApi>) {
  return fetchMock.mock.calls
    .map(([input]) => urlOf(input))
    .filter((url) => url === LIBRARY_PATH || url.startsWith(`${LIBRARY_PATH}?`))
}

function bodyOf(fetchMock: ReturnType<typeof mockApi>, key: string): unknown {
  const init = callsTo(fetchMock, key)[0]?.[1]
  return JSON.parse(init?.body as string)
}

function render(path = '/library') {
  return renderRoutes(
    [
      { path: '/library', element: <LibraryPage /> },
      { path: '/login', element: <p>Login page</p> },
    ],
    path,
  )
}

describe('LibraryPage', () => {
  it('shows public question cards', async () => {
    stubApi()

    render()

    const card = (await screen.findByText('Столица Франции?')).closest('li')
    const scope = within(card as HTMLElement)
    expect(scope.getByText('Париж')).toBeInTheDocument()
    expect(scope.getByText('Базы данных')).toBeInTheDocument()
    expect(scope.getByText('европа')).toBeInTheDocument()
    expect(scope.getByText(/Bob/)).toBeInTheDocument()
  })

  it('builds the query from filters', async () => {
    const fetchMock = stubApi()
    render()
    await screen.findByText('Столица Франции?')
    await screen.findByRole('option', { name: CATEGORY.name })

    await userEvent.selectOptions(screen.getByLabelText('Категория'), CATEGORY.id)
    await userEvent.type(screen.getByLabelText('Тэги через запятую'), 'Европа, столицы ,')
    await userEvent.type(screen.getByLabelText('Поиск'), 'столица')
    await userEvent.selectOptions(screen.getByLabelText('Сортировка'), 'old')
    await userEvent.click(screen.getByRole('button', { name: 'Найти' }))

    const expected = new URLSearchParams([
      ['category', CATEGORY.id],
      ['tags', 'европа'],
      ['tags', 'столицы'],
      ['q', 'столица'],
      ['sort', 'old'],
    ])
    await vi.waitFor(() => {
      expect(libraryUrls(fetchMock).at(-1)).toBe(`${LIBRARY_PATH}?${expected.toString()}`)
    })
    expect(libraryUrls(fetchMock)[0]).toBe(LIBRARY_PATH)
  })

  it('loads the next page with the cursor', async () => {
    const second = publicQuestion({ id: 'q2', text: 'Река в Париже?' })
    const fetchMock = stubApi((url) =>
      url.includes('cursor=c1')
        ? json({ items: [second], next_cursor: null })
        : json({ items: [Q], next_cursor: 'c1' }),
    )
    render()

    await userEvent.click(await screen.findByRole('button', { name: 'Показать ещё' }))

    expect(await screen.findByText('Река в Париже?')).toBeInTheDocument()
    expect(screen.getByText('Столица Франции?')).toBeInTheDocument()
    expect(libraryUrls(fetchMock).at(-1)).toBe(`${LIBRARY_PATH}?cursor=c1`)
    expect(screen.queryByRole('button', { name: 'Показать ещё' })).not.toBeInTheDocument()
  })

  it('adds straight to the quiz given by ?quiz=', async () => {
    const fetchMock = stubApi()
    render(`/library?quiz=${QUIZ_ID}`)

    await userEvent.click(await screen.findByRole('button', { name: 'Добавить в тест' }))

    expect(await screen.findByText('Добавлено')).toBeInTheDocument()
    expect(bodyOf(fetchMock, COPY)).toEqual({ quiz_id: QUIZ_ID })
    expect(screen.getByRole('link', { name: '← К тесту' })).toHaveAttribute(
      'href',
      `/quizzes/${QUIZ_ID}/edit`,
    )
  })

  it('asks which quiz to add to when there is no ?quiz=', async () => {
    const fetchMock = stubApi()
    render()

    await userEvent.click(await screen.findByRole('button', { name: 'Добавить в тест' }))
    await userEvent.click(await screen.findByRole('button', { name: 'SQL' }))

    expect(await screen.findByText('Добавлено')).toBeInTheDocument()
    expect(bodyOf(fetchMock, COPY)).toEqual({ quiz_id: QUIZ_ID })
  })

  it('offers a guest to sign in instead of adding', async () => {
    stubApi()
    render()
    act(() => {
      useSession.getState().reset()
    })

    expect(await screen.findByRole('link', { name: 'Войдите, чтобы добавить' })).toHaveAttribute(
      'href',
      '/login',
    )
    expect(screen.queryByRole('button', { name: 'Добавить в тест' })).not.toBeInTheDocument()
  })
})

function urlOf(input: Parameters<typeof fetch>[0]): string {
  return typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
}
