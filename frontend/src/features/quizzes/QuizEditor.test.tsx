import { cleanup, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import type { Quiz } from '../../api/quizzes'
import { apiError, callsTo, json, mockApi } from '../../test/mockApi'
import { renderRoutes } from '../../test/render'
import { question } from '../questions/fixtures'
import { Q1, Q2, Q3, QUIZ_ID, quiz } from './fixtures'
import { QuizEditorPage } from './QuizEditorPage'

const URL = `/api/v1/quizzes/${QUIZ_ID}`
const ORDER = `PUT ${URL}/questions`
const MINE = 'GET /api/v1/questions/mine'

/** A tiny in-memory backend: PUT changes what the next GET returns. */
function server(initial: Quiz = quiz(), extra: ReturnType<typeof question>[] = []) {
  let state = initial
  const all = [Q1, Q2, Q3, ...extra]
  const fetchMock = mockApi({
    [`GET ${URL}`]: () => json(state),
    [ORDER]: (init) => {
      const ids = JSON.parse(init.body as string) as string[]
      state = {
        ...state,
        questions: all
          .filter((q) => ids.includes(q.id))
          .sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id)),
      }
      return json(state)
    },
    [`PATCH ${URL}`]: (init) => {
      state = {
        ...state,
        ...(JSON.parse(init.body as string) as Partial<Quiz>),
      }
      return json(state)
    },
    [MINE]: () => json({ items: all, total: all.length }),
  })
  return fetchMock
}

function renderEditor() {
  return renderRoutes(
    [{ path: '/quizzes/:id/edit', element: <QuizEditorPage /> }],
    `/quizzes/${QUIZ_ID}/edit`,
  )
}

async function shownOrder() {
  const list = await screen.findByRole('list', { name: 'Вопросы теста' })
  return within(list)
    .getAllByRole('listitem')
    .map((item) => within(item).getByTestId('question-text').textContent)
}

function sentOrders(fetchMock: ReturnType<typeof mockApi>) {
  return callsTo(fetchMock, ORDER).map(([, init]) => JSON.parse(init?.body as string) as string[])
}

/** jsdom has no layout: give list rows a vertical stack so dnd-kit can measure them. */
function stubLayout() {
  const ROW = 50
  vi.spyOn(HTMLElement.prototype, 'getBoundingClientRect').mockImplementation(function (
    this: HTMLElement,
  ) {
    const row = this.closest('li')
    const index = row?.parentElement ? Array.from(row.parentElement.children).indexOf(row) : 0
    const top = index * ROW
    return {
      x: 0,
      y: top,
      top,
      left: 0,
      right: 300,
      bottom: top + ROW - 10,
      width: 300,
      height: ROW - 10,
      toJSON: () => ({}),
    }
  })
}

async function dragDown(text: string) {
  stubLayout()
  const handle = screen.getByRole('button', { name: `Переместить «${text}»` })
  handle.focus()
  await userEvent.keyboard('[Space]')
  await userEvent.keyboard('[ArrowDown]')
  await userEvent.keyboard('[Space]')
}

describe('QuizEditorPage', () => {
  it('shows settings and questions in server order', async () => {
    server()
    renderEditor()

    expect(await shownOrder()).toEqual(['Первый вопрос', 'Второй вопрос', 'Третий вопрос'])
    expect(screen.getByLabelText('Название')).toHaveValue('История')
    expect(screen.getByLabelText('Время на вопрос, сек')).toHaveValue(30)
    expect(screen.getByLabelText('Перемешивать варианты')).toBeChecked()
  })

  it('sends the new order after dragging and restores it after reload', async () => {
    const fetchMock = server()
    renderEditor()
    await shownOrder()

    await dragDown('Первый вопрос')

    expect(await shownOrder()).toEqual(['Второй вопрос', 'Первый вопрос', 'Третий вопрос'])
    await vi.waitFor(() => {
      expect(sentOrders(fetchMock)).toEqual([['q2', 'q1', 'q3']])
    })

    cleanup()
    renderEditor()
    expect(await shownOrder()).toEqual(['Второй вопрос', 'Первый вопрос', 'Третий вопрос'])
  })

  it('rolls the order back when saving fails', async () => {
    server()
    mockApi({
      [`GET ${URL}`]: () => json(quiz()),
      [ORDER]: () =>
        apiError(422, 'VALIDATION_ERROR', 'bad', {
          fields: { questions: 'x' },
        }),
    })
    renderEditor()
    await shownOrder()

    await dragDown('Первый вопрос')

    expect(await screen.findByText('Не удалось сохранить порядок')).toBeInTheDocument()
    expect(await shownOrder()).toEqual(['Первый вопрос', 'Второй вопрос', 'Третий вопрос'])
  })

  it('adds a question from my questions to the end', async () => {
    const extra = question({ id: 'q4', text: 'Четвёртый вопрос' })
    const fetchMock = server(quiz(), [extra])
    renderEditor()
    await shownOrder()

    await userEvent.click(screen.getByRole('button', { name: 'Добавить вопрос' }))
    const dialog = await screen.findByRole('dialog')
    expect(within(dialog).queryByText('Первый вопрос')).not.toBeInTheDocument()
    expect(within(dialog).getByRole('link', { name: 'Создать новый' })).toHaveAttribute(
      'href',
      '/questions/new',
    )
    await userEvent.click(
      await within(dialog).findByRole('button', {
        name: 'Добавить «Четвёртый вопрос»',
      }),
    )

    await vi.waitFor(() => {
      expect(sentOrders(fetchMock)).toEqual([['q1', 'q2', 'q3', 'q4']])
    })
    expect(await shownOrder()).toContain('Четвёртый вопрос')
  })

  it('removes a question from the quiz', async () => {
    const fetchMock = server()
    renderEditor()
    await shownOrder()

    await userEvent.click(screen.getByRole('button', { name: 'Убрать «Второй вопрос»' }))

    await vi.waitFor(() => {
      expect(sentOrders(fetchMock)).toEqual([['q1', 'q3']])
    })
  })

  it('saves settings and shows backend errors at the fields', async () => {
    const fetchMock = server()
    renderEditor()
    await shownOrder()

    const time = screen.getByLabelText('Время на вопрос, сек')
    await userEvent.clear(time)
    await userEvent.type(time, '60')
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить настройки' }))

    await vi.waitFor(() => {
      expect(callsTo(fetchMock, `PATCH ${URL}`)).toHaveLength(1)
    })
    const [, init] = callsTo(fetchMock, `PATCH ${URL}`)[0] ?? []
    expect(JSON.parse(init?.body as string)).toMatchObject({
      default_time_limit_sec: 60,
    })

    mockApi({
      [`GET ${URL}`]: () => json(quiz()),
      [`PATCH ${URL}`]: () =>
        apiError(422, 'VALIDATION_ERROR', 'bad', {
          fields: { title: 'Слишком длинное' },
        }),
    })
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить настройки' }))
    expect(await screen.findByText('Слишком длинное')).toBeInTheDocument()
  })

  it('blocks invalid time limit on the client', async () => {
    const fetchMock = server()
    renderEditor()
    await shownOrder()

    const time = screen.getByLabelText('Время на вопрос, сек')
    await userEvent.clear(time)
    await userEvent.type(time, '301')
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить настройки' }))

    expect(await screen.findByText('От 5 до 300 секунд')).toBeInTheDocument()
    expect(callsTo(fetchMock, `PATCH ${URL}`)).toHaveLength(0)
  })

  it('links to the library for this quiz; room creation is still disabled', async () => {
    server()
    renderEditor()
    await shownOrder()

    expect(screen.getByRole('link', { name: 'Из библиотеки' })).toHaveAttribute(
      'href',
      `/library?quiz=${QUIZ_ID}`,
    )
    expect(screen.getByRole('button', { name: 'Создать комнату' })).toBeDisabled()
  })
})
