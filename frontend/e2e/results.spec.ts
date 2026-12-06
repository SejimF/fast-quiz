import { expect, test } from '@playwright/test'

import { resultsFixture } from '../src/features/results/fixtures'

for (const size of [1, 50]) {
  test(`results charts fit a narrow viewport with ${size} players`, async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 })
    const results = resultsFixture(size)
    const first = results.rounds.at(0)
    if (!first) throw new Error('Missing fixture round')
    results.rounds = Array.from({ length: 10 }, (_, index) => ({
      ...first, index,
      answers: first.answers.map((answer) => ({
        ...answer,
        time_ms: answer.time_ms ?? 1000 + index * 100,
        status: answer.status === 'no_answer' ? 'wrong' : answer.status,
      })),
    }))
    for (const series of results.series.cumulative_score) {
      series.points = results.rounds.map(({ index }) => (series.points[0] ?? 0) * (index + 1))
    }

    await page.route('**/api/v1/auth/refresh', (route) => route.fulfill({ json: {
      user: {
        id: 'player-0', username: 'test_host', display_name: 'Игрок 1',
        email: 'test@example.com', created_at: results.room.started_at,
      },
      access_token: 'fixture-token',
    } }))
    await page.route('**/api/v1/invites', (route) => route.fulfill({ json: [] }))
    await page.route('**/api/v1/auth/centrifugo-token', (route) => route.fulfill({ status: 401 }))
    await page.route('**/api/v1/rooms/room-1', (route) => route.fulfill({ json: {
      id: 'room-1', host_id: 'player-0', code: 'ABC234', status: 'finished',
      settings: { title: results.room.quiz_title }, players: [], countdown_starts_at: null, seq: 10,
    } }))
    await page.route('**/api/v1/rooms/room-1/results', (route) => route.fulfill({ json: results }))
    await page.goto('/rooms/room-1')
    await page.getByRole('combobox', { name: 'Игроки на графиках' }).selectOption('all')

    const line = page.getByRole('region', { name: 'Накопленные очки по вопросам' })
    const bars = page.getByRole('region', { name: 'Время ответа в секундах по вопросам' })
    await expect(line.locator('svg.recharts-surface')).toBeVisible()
    await expect(bars.locator('svg.recharts-surface')).toBeVisible()
    expect(await bars.evaluate((element) => element.scrollWidth > element.clientWidth)).toBe(true)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)

    const labels = bars.locator('.recharts-xAxis-tick-labels .recharts-cartesian-axis-tick-value')
    await expect(labels.first()).toBeVisible()
    const ticks = await labels.evaluateAll((elements) => elements.map((element) => ({
        left: element.getBoundingClientRect().left,
        right: element.getBoundingClientRect().right,
      })))
    expect(ticks.length).toBeGreaterThan(1)
    expect(ticks.every((tick, index) => index === 0 || tick.left >= (ticks[index - 1]?.right ?? 0))).toBe(true)
  })
}
