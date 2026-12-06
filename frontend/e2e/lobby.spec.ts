import { randomUUID } from 'node:crypto'

import { expect, test, type APIRequestContext, type Page } from '@playwright/test'

const password = 'Lobby-E2E-password'

async function register(request: APIRequestContext, username: string, displayName: string) {
  const response = await request.post('/api/v1/auth/register', {
    data: { email: `${username}@example.com`, username, password, display_name: displayName },
  })
  await expect(response).toBeOK()
  const data = (await response.json()) as { access_token: string }
  return { Authorization: `Bearer ${data.access_token}` }
}

async function login(page: Page, username: string) {
  await page.goto('/login')
  await page.getByLabel('Email или имя пользователя').fill(username)
  await page.getByLabel('Пароль').fill(password)
  await page.getByRole('button', { name: 'Войти' }).click()
  await expect(page.getByRole('heading', { name: 'Мои тесты' })).toBeVisible()
}

test('two browsers receive invitations and finish a round together', async ({
  baseURL, browser, request,
}) => {
  const suffix = randomUUID().slice(0, 8)
  const hostName = `host_${suffix}`
  const guestName = `guest_${suffix}`
  const headers = await register(request, hostName, 'Организатор')
  await register(request, guestName, 'Участник')

  const quizResponse = await request.post('/api/v1/quizzes', { headers, data: { title: 'Викторина' } })
  await expect(quizResponse).toBeOK()
  const quiz = (await quizResponse.json()) as { id: string }
  const questionResponse = await request.post('/api/v1/questions', {
    headers,
    data: {
      type: 'single',
      text: 'Сколько дней в неделе?',
      options: [{ text: '7', is_correct: true }, { text: '6', is_correct: false }],
    },
  })
  await expect(questionResponse).toBeOK()
  const question = (await questionResponse.json()) as { id: string }
  await expect(await request.put(`/api/v1/quizzes/${quiz.id}/questions`, {
    headers, data: [question.id],
  })).toBeOK()

  const hostContext = await browser.newContext({ baseURL })
  const guestContext = await browser.newContext({ baseURL })
  try {
    const host = await hostContext.newPage()
    const guest = await guestContext.newPage()
    await Promise.all([login(host, hostName), login(guest, guestName)])

    await host.getByRole('button', { name: 'Создать комнату' }).click()
    const start = host.getByRole('button', { name: 'Старт' })
    await expect(start).toBeDisabled()
    await host.getByLabel('Имя пользователя').fill(guestName)
    await host.getByRole('button', { name: 'Найти' }).click()
    await host.getByRole('button', { name: 'Пригласить', exact: true }).click()
    await expect(guest.getByText('Организатор приглашает в «Викторина»')).toBeVisible()
    await guest.getByRole('button', { name: 'Принять' }).click()

    const guestRow = host.getByRole('listitem').filter({ hasText: 'Участник' })
    await expect(guestRow.getByText('В сети', { exact: true })).toBeVisible()
    await guest.getByRole('button', { name: 'Готов', exact: true }).click()
    await expect(guestRow.getByText('Готов', { exact: true })).toBeVisible()
    await expect(start).toBeDisabled()
    await host.getByRole('button', { name: 'Готов', exact: true }).click()
    const hostRow = guest.getByRole('listitem').filter({ hasText: 'Организатор' })
    await expect(hostRow.getByText('Готов', { exact: true })).toBeVisible()
    await expect(guest.getByRole('button', { name: 'Старт' })).toHaveCount(0)
    await expect(start).toBeEnabled()
    await start.click()
    await expect(guest.getByText(/Старт через|Обратный отсчёт завершён|Вопрос 1 из 1/)).toBeVisible()
    await guest.getByRole('radio', { name: '7', exact: true }).check()
    await guest.getByRole('button', { name: 'Ответить' }).click()
    await expect(guest.getByText(/Ответ принят за/)).toBeVisible()
    await expect(host.getByText('Ответили 1 из 2')).toBeVisible()
    await expect(host.getByText('Верный ответ', { exact: true })).toHaveCount(0)
    await host.getByRole('radio', { name: '6', exact: true }).check()
    await host.getByRole('button', { name: 'Ответить' }).click()
    await expect(guest.getByRole('heading', { name: 'Итоги игры' })).toBeVisible()
    await expect(guest.getByText('Верный ответ', { exact: true })).toBeVisible()
    await expect(guest.getByRole('heading', { name: 'Рейтинг' })).toBeVisible()
    await expect(guest.getByRole('region', { name: 'Матрица ответов игроков' })).toBeVisible()
    await expect(guest.getByText('Ход игры')).toBeVisible()
    await guest.getByRole('link', { name: 'История игр' }).click()
    await expect(guest.getByRole('heading', { name: 'История игр' })).toBeVisible()
    await guest.getByRole('link', { name: 'Викторина' }).click()
    await expect(guest.getByRole('heading', { name: 'Итоги игры' })).toBeVisible()

    await host.getByRole('link', { name: 'Мои тесты' }).click()
    await host.getByRole('button', { name: 'Создать комнату' }).click()
    const joinLink = host.getByRole('link', { name: 'Ссылка для входа' })
    const joinPath = await joinLink.getAttribute('href')
    if (!joinPath) throw new Error('Room has no join link')
    await guest.goto(joinPath)
    await guest.getByRole('button', { name: 'Войти в комнату' }).click()
    await expect(host.getByRole('listitem').filter({ hasText: 'Участник' })).toBeVisible()
  } finally {
    await Promise.all([hostContext.close(), guestContext.close()])
  }
})
