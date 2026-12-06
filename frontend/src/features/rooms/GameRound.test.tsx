import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'

import { submitAnswer, type CurrentRound, type RoomState } from '../../api/rooms'
import { renderPage } from '../../test/render'
import { GameRound } from './GameRound'

vi.mock('../../api/rooms', async (importOriginal) => ({
  ...await importOriginal<typeof import('../../api/rooms')>(),
  submitAnswer: vi.fn(),
}))

function roundState(): CurrentRound {
  return {
    index: 0,
    total: 3,
    question: {
      text: 'Столица России?', type: 'single',
      options: [{ id: 'm', text: 'Москва' }, { id: 'k', text: 'Казань' }],
    },
    started_at: new Date().toISOString(),
    deadline_at: new Date(Date.now() + 20000).toISOString(),
    answered_count: 0,
    player_total: 2,
    review: null,
  }
}

const room: RoomState = {
  id: 'room-1', host_id: 'host', code: 'ABC234', status: 'in_progress',
  settings: { title: 'Викторина' }, players: [], countdown_starts_at: null, seq: 1,
}

describe('GameRound', () => {
  it('accepts a single answer and disables the options after submission', async () => {
    vi.mocked(submitAnswer).mockResolvedValue({ round_index: 0, response_time_ms: 4100 })
    renderPage(<GameRound room={room} round={roundState()} active />)
    const user = userEvent.setup()
    const option = screen.getByRole('radio', { name: 'Москва' })
    await user.click(option)
    await user.click(screen.getByRole('button', { name: 'Ответить' }))
    expect(await screen.findByText('Ответ принят за 4.10 с')).toBeInTheDocument()
    await waitFor(() => {
      expect(option).toBeDisabled()
    })
    expect(submitAnswer).toHaveBeenCalledWith('room-1', 0, { option_ids: ['m'] })
    expect(screen.queryByText('Верный ответ')).not.toBeInTheDocument()
  })

  it('reveals only the correct option and shows the personal score during review', () => {
    const round = roundState()
    round.review = { correct: ['m'], explanation: 'Пояснение к вопросу', next_at: null }
    renderPage(<GameRound room={{
      ...room, my_result: { score: 900, total_score: 900, rank: 1, is_correct: true },
    }} round={round} active />)
    expect(screen.getAllByText('Верный ответ')).toHaveLength(1)
    expect(screen.getByRole('radio', { name: /Москва/ }).closest('label')).toHaveTextContent('Верный ответ')
    expect(screen.getByText('Пояснение к вопросу')).toBeInTheDocument()
    expect(screen.getByText(/900 очков за раунд/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Ответить' })).not.toBeInTheDocument()
  })
})
