import { screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it } from 'vitest'

import { apiError, callsTo, json, mockApi } from '../../test/mockApi'
import { renderRoutes } from '../../test/render'
import { CATEGORY, question } from './fixtures'
import { QuestionEditorPage } from './QuestionEditorPage'

const CREATE = 'POST /api/v1/questions'
const Q_ID = question().id
const GET = `GET /api/v1/questions/${Q_ID}`
const PATCH = `PATCH /api/v1/questions/${Q_ID}`

function renderNew() {
  return renderRoutes(
    [
      { path: '/questions/new', element: <QuestionEditorPage /> },
      { path: '/questions', element: <p>Questions list</p> },
    ],
    '/questions/new',
  )
}

function bodyOf(fetchMock: ReturnType<typeof mockApi>, key: string): unknown {
  const init = callsTo(fetchMock, key)[0]?.[1]
  expect(typeof init?.body).toBe('string')
  return JSON.parse(init?.body as string)
}

async function chooseType(label: 'Один ответ' | 'Несколько ответов' | 'Текстовый ответ') {
  await userEvent.click(screen.getByRole('radio', { name: label }))
}

async function fillText(value = 'Столица России?') {
  await userEvent.type(screen.getByLabelText('Текст вопроса'), value)
}

async function fillOptions(...texts: string[]) {
  for (const [index, text] of texts.entries()) {
    await userEvent.type(screen.getByLabelText(`Вариант ${String(index + 1)}`), text)
  }
}

describe('QuestionEditor: fields by type', () => {
  it('single by default: options with one-of-many correctness', async () => {
    mockApi({})
    renderNew()

    expect(await screen.findByRole('radio', { name: 'Один ответ' })).toBeChecked()
    expect(screen.getByLabelText('Вариант 1')).toBeInTheDocument()
    expect(screen.getByLabelText('Вариант 2')).toBeInTheDocument()
    expect(screen.getByRole('radio', { name: 'Верный вариант 1' })).toBeInTheDocument()
    expect(screen.queryByLabelText('Допустимый ответ 1')).not.toBeInTheDocument()
  })

  it('multiple uses checkboxes, text uses accepted answers', async () => {
    mockApi({})
    renderNew()

    await chooseType('Несколько ответов')
    expect(screen.getByRole('checkbox', { name: 'Верный вариант 1' })).toBeInTheDocument()

    await chooseType('Текстовый ответ')
    expect(screen.getByLabelText('Допустимый ответ 1')).toBeInTheDocument()
    expect(screen.queryByLabelText('Вариант 1')).not.toBeInTheDocument()
    expect(screen.getByRole('checkbox', { name: 'Учитывать регистр' })).toBeInTheDocument()
  })

  it('single: marking another option correct unmarks the previous one', async () => {
    mockApi({})
    renderNew()

    await userEvent.click(await screen.findByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 2' }))

    expect(screen.getByRole('radio', { name: 'Верный вариант 1' })).not.toBeChecked()
    expect(screen.getByRole('radio', { name: 'Верный вариант 2' })).toBeChecked()
  })

  it('adds and removes options', async () => {
    mockApi({})
    renderNew()

    await userEvent.click(await screen.findByRole('button', { name: 'Добавить вариант' }))
    expect(screen.getByLabelText('Вариант 3')).toBeInTheDocument()

    await userEvent.click(screen.getByRole('button', { name: 'Удалить вариант 3' }))
    expect(screen.queryByLabelText('Вариант 3')).not.toBeInTheDocument()
  })
})

describe('QuestionEditor: client validation blocks invalid questions', () => {
  it('single with two correct options cannot be sent (AC7)', async () => {
    const fetchMock = mockApi({})
    renderNew()

    await chooseType('Несколько ответов')
    await fillText()
    await fillOptions('Москва', 'Петербург')
    await userEvent.click(screen.getByRole('checkbox', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('checkbox', { name: 'Верный вариант 2' }))
    await chooseType('Один ответ')
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Отметьте ровно один верный вариант')).toBeInTheDocument()
    expect(callsTo(fetchMock, CREATE)).toHaveLength(0)
  })

  it('multiple without a correct option cannot be sent', async () => {
    const fetchMock = mockApi({})
    renderNew()

    await chooseType('Несколько ответов')
    await fillText()
    await fillOptions('a', 'b')
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Отметьте хотя бы один верный вариант')).toBeInTheDocument()
    expect(callsTo(fetchMock, CREATE)).toHaveLength(0)
  })

  it('text without accepted answers cannot be sent', async () => {
    const fetchMock = mockApi({})
    renderNew()

    await chooseType('Текстовый ответ')
    await fillText()
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Добавьте хотя бы один допустимый ответ')).toBeInTheDocument()
    expect(callsTo(fetchMock, CREATE)).toHaveLength(0)
  })

  it('requires the question text', async () => {
    const fetchMock = mockApi({})
    renderNew()

    await fillOptions('a', 'b')
    await userEvent.click(await screen.findByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Введите текст вопроса')).toBeInTheDocument()
    expect(callsTo(fetchMock, CREATE)).toHaveLength(0)
  })
})

describe('QuestionEditor: saving', () => {
  it('creates a single question and returns to the list', async () => {
    const fetchMock = mockApi({ [CREATE]: () => json(question(), 201) })
    const router = renderNew()

    await fillText()
    await fillOptions('Москва', 'Казань')
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Questions list')).toBeInTheDocument()
    expect(router.state.location.pathname).toBe('/questions')
    expect(bodyOf(fetchMock, CREATE)).toEqual({
      type: 'single',
      text: 'Столица России?',
      explanation: null,
      category: null,
      tags: [],
      options: [
        { text: 'Москва', is_correct: true },
        { text: 'Казань', is_correct: false },
      ],
      text_answers: [],
      time_limit_sec: null,
      points: 1000,
    })
  })

  it('creates a text question with answers and text check', async () => {
    const fetchMock = mockApi({ [CREATE]: () => json(question({ type: 'text' }), 201) })
    renderNew()

    await chooseType('Текстовый ответ')
    await fillText()
    await userEvent.type(screen.getByLabelText('Допустимый ответ 1'), 'Москва')
    await userEvent.click(screen.getByRole('button', { name: 'Добавить ответ' }))
    await userEvent.type(screen.getByLabelText('Допустимый ответ 2'), 'г. Москва')
    await userEvent.click(screen.getByRole('checkbox', { name: 'Учитывать регистр' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    await screen.findByText('Questions list')
    expect(bodyOf(fetchMock, CREATE)).toMatchObject({
      type: 'text',
      options: [],
      text_answers: ['Москва', 'г. Москва'],
      text_check: { case_sensitive: true, fuzzy_distance: 0 },
    })
  })

  it('shows backend errors next to the fields', async () => {
    mockApi({
      [CREATE]: () =>
        apiError(422, 'VALIDATION_ERROR', 'Validation failed', {
          fields: { options: 'Exactly one option must be correct', text: 'Too long' },
        }),
    })
    renderNew()

    await fillText()
    await fillOptions('a', 'b')
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    expect(await screen.findByText('Exactly one option must be correct')).toBeInTheDocument()
    expect(screen.getByText('Too long')).toBeInTheDocument()
    expect(screen.getByLabelText('Текст вопроса')).toHaveAttribute('aria-invalid', 'true')
  })

  it('edits an existing question with PATCH', async () => {
    const fetchMock = mockApi({
      [GET]: () => json(question()),
      [PATCH]: () => json(question({ text: 'Новый' })),
    })
    renderRoutes(
      [
        { path: '/questions/:id', element: <QuestionEditorPage /> },
        { path: '/questions', element: <p>Questions list</p> },
      ],
      `/questions/${Q_ID}`,
    )

    const text = await screen.findByLabelText('Текст вопроса')
    expect(text).toHaveValue('Какие из этих СУБД реляционные?')
    expect(screen.getByRole('radio', { name: 'Несколько ответов' })).toBeChecked()
    expect(screen.getByRole('checkbox', { name: 'Верный вариант 1' })).toBeChecked()
    expect(screen.getByText('sql')).toBeInTheDocument()
    expect(screen.getByRole('combobox', { name: 'Категория' })).toHaveValue('Базы данных')

    await userEvent.clear(text)
    await userEvent.type(text, 'Новый')
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    await screen.findByText('Questions list')
    expect(bodyOf(fetchMock, PATCH)).toMatchObject({
      text: 'Новый',
      category: { id: CATEGORY.id },
      tags: ['sql'],
    })
  })
})

describe('QuestionEditor: category and tags', () => {
  it('suggests categories and offers to create a new one', async () => {
    const fetchMock = mockApi({
      'GET /api/v1/categories?q=%D0%A5%D0%B8%D0%BC': () => json([]),
      [CREATE]: () => json(question(), 201),
    })
    renderNew()

    await userEvent.type(screen.getByRole('combobox', { name: 'Категория' }), 'Хим')
    await userEvent.click(await screen.findByRole('option', { name: 'Создать «Хим»' }))
    await fillText()
    await fillOptions('a', 'b')
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    await screen.findByText('Questions list')
    expect(bodyOf(fetchMock, CREATE)).toMatchObject({ category: { name: 'Хим' } })
  })

  it('picks an existing category from suggestions', async () => {
    const fetchMock = mockApi({
      'GET /api/v1/categories?q=%D0%B1%D0%B0%D0%B7': () => json([CATEGORY]),
      [CREATE]: () => json(question(), 201),
    })
    renderNew()

    await userEvent.type(screen.getByRole('combobox', { name: 'Категория' }), 'баз')
    const listbox = await screen.findByRole('listbox', { name: 'Категории' })
    expect(await within(listbox).findByRole('option', { name: 'Базы данных' })).toBeInTheDocument()
    expect(within(listbox).getByRole('option', { name: 'Создать «баз»' })).toBeInTheDocument()
    await userEvent.click(within(listbox).getByRole('option', { name: 'Базы данных' }))
    await fillText()
    await fillOptions('a', 'b')
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    await screen.findByText('Questions list')
    expect(bodyOf(fetchMock, CREATE)).toMatchObject({ category: { id: CATEGORY.id } })
  })

  it('does not offer to create a category that already exists by slug', async () => {
    const typed = '  БАЗЫ  данных'
    const query = new URLSearchParams({ q: typed.trim() }).toString()
    mockApi({ [`GET /api/v1/categories?${query}`]: () => json([CATEGORY]) })
    renderNew()

    await userEvent.type(screen.getByRole('combobox', { name: 'Категория' }), typed)

    const listbox = await screen.findByRole('listbox', { name: 'Категории' })
    expect(await within(listbox).findByRole('option', { name: 'Базы данных' })).toBeInTheDocument()
    expect(within(listbox).queryByRole('option', { name: /Создать/ })).not.toBeInTheDocument()
  })

  it('adds tags as lowercase chips with autocomplete', async () => {
    const fetchMock = mockApi({
      'GET /api/v1/tags?q=po': () => json([{ id: 't1', name: 'postgres' }]),
      [CREATE]: () => json(question(), 201),
    })
    renderNew()

    const tags = screen.getByRole('combobox', { name: 'Тэги' })
    await userEvent.type(tags, 'SQL{Enter}')
    await userEvent.type(tags, 'po')
    await userEvent.click(await screen.findByRole('option', { name: 'postgres' }))
    expect(screen.getByText('sql')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Удалить тэг sql' }))
    expect(screen.queryByText('sql')).not.toBeInTheDocument()

    await fillText()
    await fillOptions('a', 'b')
    await userEvent.click(screen.getByRole('radio', { name: 'Верный вариант 1' }))
    await userEvent.click(screen.getByRole('button', { name: 'Сохранить' }))

    await screen.findByText('Questions list')
    expect(bodyOf(fetchMock, CREATE)).toMatchObject({ tags: ['postgres'] })
  })
})

describe('QuestionEditor: publication', () => {
  const PUBLISH = `POST /api/v1/questions/${Q_ID}/publish`
  const UNPUBLISH = `POST /api/v1/questions/${Q_ID}/unpublish`

  function renderEdit() {
    renderRoutes([{ path: '/questions/:id', element: <QuestionEditorPage /> }], `/questions/${Q_ID}`)
  }

  it('publishes and unpublishes an existing question', async () => {
    let current = question()
    const fetchMock = mockApi({
      [GET]: () => json(current),
      [PUBLISH]: () => json((current = question({ is_public: true }))),
      [UNPUBLISH]: () => json((current = question({ is_public: false }))),
    })
    renderEdit()

    await userEvent.click(await screen.findByRole('button', { name: 'Опубликовать' }))

    expect(await screen.findByText('Вопрос в библиотеке')).toBeInTheDocument()
    expect(callsTo(fetchMock, PUBLISH)).toHaveLength(1)

    await userEvent.click(screen.getByRole('button', { name: 'Снять с публикации' }))

    expect(await screen.findByRole('button', { name: 'Опубликовать' })).toBeInTheDocument()
    expect(callsTo(fetchMock, UNPUBLISH)).toHaveLength(1)
  })

  it('explains that a category is required', async () => {
    mockApi({
      [GET]: () => json(question({ category: null })),
      [PUBLISH]: () =>
        apiError(422, 'VALIDATION_ERROR', 'Validation failed', {
          fields: { category: 'A public question needs a category' },
        }),
    })
    renderEdit()

    await userEvent.click(await screen.findByRole('button', { name: 'Опубликовать' }))

    expect(
      await screen.findByText('Чтобы опубликовать вопрос, выберите категорию и сохраните'),
    ).toBeInTheDocument()
  })

  it('a new question has no publish button', async () => {
    mockApi({})
    renderNew()

    await screen.findByLabelText('Текст вопроса')
    expect(screen.queryByRole('button', { name: 'Опубликовать' })).not.toBeInTheDocument()
  })
})
