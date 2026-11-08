import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { callsTo, json, mockApi } from '../../test/mockApi'
import { renderPage } from '../../test/render'
import { CATEGORY, question } from './fixtures'
import { MyQuestionsPage } from './MyQuestionsPage'

const MINE = 'GET /api/v1/questions/mine'
const CATEGORIES = { 'GET /api/v1/categories': () => json([CATEGORY]) }

function page(items: ReturnType<typeof question>[]) {
  return json({ items, total: items.length })
}

describe('MyQuestionsPage', () => {
  it('shows my questions in a table', async () => {
    mockApi({
      ...CATEGORIES,
      [MINE]: () =>
        page([question(), question({ id: 'q2', type: 'text', text: 'Столица?', category: null })]),
    })
    renderPage(<MyQuestionsPage />, '/questions')

    const table = await screen.findByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows).toHaveLength(2)
    expect(within(rows[0] as HTMLElement).getByText('Какие из этих СУБД реляционные?')).toBeInTheDocument()
    expect(within(rows[0] as HTMLElement).getByText('Несколько ответов')).toBeInTheDocument()
    expect(within(rows[0] as HTMLElement).getByText('Базы данных')).toBeInTheDocument()
    expect(within(rows[1] as HTMLElement).getByText('Текстовый ответ')).toBeInTheDocument()
    expect(screen.getByText('Всего: 2')).toBeInTheDocument()
  })

  it('shows an empty state', async () => {
    mockApi({ ...CATEGORIES, [MINE]: () => page([]) })
    renderPage(<MyQuestionsPage />, '/questions')

    expect(await screen.findByText('Вопросов пока нет')).toBeInTheDocument()
  })

  it('sends filters as query parameters', async () => {
    const fetchMock = mockApi({
      ...CATEGORIES,
      [MINE]: () => page([]),
      [`${MINE}?type=text`]: () => page([]),
      [`${MINE}?type=text&category=${CATEGORY.id}`]: () => page([]),
      [`${MINE}?type=text&category=${CATEGORY.id}&tag=sql&q=%D1%81%D1%82%D0%BE%D0%BB%D0%B8%D1%86%D0%B0`]:
        () => page([question()]),
    })
    renderPage(<MyQuestionsPage />, '/questions')
    await screen.findByText('Вопросов пока нет')

    await userEvent.selectOptions(screen.getByLabelText('Тип'), 'text')
    await userEvent.selectOptions(screen.getByLabelText('Категория'), CATEGORY.id)
    await userEvent.type(screen.getByLabelText('Тэг'), 'sql')
    await userEvent.type(screen.getByLabelText('Поиск по тексту'), 'столица')
    await userEvent.click(screen.getByRole('button', { name: 'Найти' }))

    expect(await screen.findByRole('table')).toBeInTheDocument()
    expect(
      callsTo(
        fetchMock,
        `${MINE}?type=text&category=${CATEGORY.id}&tag=sql&q=%D1%81%D1%82%D0%BE%D0%BB%D0%B8%D1%86%D0%B0`,
      ),
    ).toHaveLength(1)
  })

  it('links each question to its editor and offers a create button', async () => {
    mockApi({ ...CATEGORIES, [MINE]: () => page([question()]) })
    renderPage(<MyQuestionsPage />, '/questions')

    const link = await screen.findByRole('link', { name: 'Какие из этих СУБД реляционные?' })
    expect(link).toHaveAttribute('href', `/questions/${question().id}`)
    expect(screen.getByRole('link', { name: 'Новый вопрос' })).toHaveAttribute(
      'href',
      '/questions/new',
    )
  })
})

describe('MyQuestionsPage: publication', () => {
  it('marks public questions with a badge', async () => {
    mockApi({
      ...CATEGORIES,
      [MINE]: () => page([question({ is_public: true }), question({ id: 'q2', text: 'Черновик' })]),
    })
    renderPage(<MyQuestionsPage />, '/questions')

    const rows = within(await screen.findByRole('table')).getAllByRole('row').slice(1)
    expect(within(rows[0] as HTMLElement).getByText('Публичный')).toBeInTheDocument()
    expect(within(rows[1] as HTMLElement).queryByText('Публичный')).not.toBeInTheDocument()
  })
})
