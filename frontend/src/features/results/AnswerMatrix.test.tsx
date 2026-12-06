import { render, screen, within } from '@testing-library/react'
import { assert, expect, it } from 'vitest'

import { AnswerMatrix } from './AnswerMatrix'
import { resultsFixture } from './fixtures'

it('colors every answer status and fills cells without an answer', () => {
  const { rounds, leaderboard } = resultsFixture(4)
  render(<AnswerMatrix rounds={rounds} players={leaderboard} />)
  const cells = screen.getAllByRole('cell')
  const [first, second, third, fourth] = cells
  assert(first && second && third && fourth)
  expect(first).toHaveClass('bg-green-100')
  expect(second).toHaveClass('bg-amber-100')
  expect(third).toHaveClass('bg-red-100')
  expect(fourth).toHaveClass('bg-slate-100')
  expect(within(first).getByText(/1,2 с/)).toBeInTheDocument()
  expect(within(fourth).getByText('Нет ответа')).toBeInTheDocument()
})
