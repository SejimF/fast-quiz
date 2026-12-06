import { act, screen, waitFor } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'

import { getRoom, type RoomState } from '../../api/rooms'
import { CentrifugeProvider } from '../../realtime/centrifuge'
import { FakeCentrifuge } from '../../realtime/fakeCentrifuge'
import { USER } from '../../test/mockApi'
import { renderRoutes } from '../../test/render'
import { LobbyPage } from './LobbyPage'

vi.mock('../../api/rooms', async (importOriginal) => ({
  ...await importOriginal<typeof import('../../api/rooms')>(),
  getRoom: vi.fn(),
}))

function room(hostId = USER.id): RoomState {
  return {
    id: 'room-1',
    host_id: hostId,
    code: 'ABC234',
    status: 'lobby',
    settings: { title: 'Викторина' },
    countdown_starts_at: null,
    seq: 1,
    players: [
      { id: USER.id, display_name: USER.display_name, is_ready: true },
      { id: 'guest', display_name: 'Второй игрок', is_ready: false },
    ],
  }
}

function renderLobby() {
  const realtime = new FakeCentrifuge()
  renderRoutes([{
    path: '/rooms/:id',
    element: <CentrifugeProvider client={realtime.asClient()}><LobbyPage /></CentrifugeProvider>,
  }], '/rooms/room-1')
  return realtime
}

describe('Lobby start', () => {
  it('enables Start for the host after the other player becomes ready', async () => {
    const initial = room()
    vi.mocked(getRoom).mockResolvedValue(initial)
    const realtime = renderLobby()
    const start = await screen.findByRole('button', { name: 'Старт' })
    expect(start).toBeDisabled()

    vi.mocked(getRoom).mockResolvedValue({
      ...initial, seq: 2, players: initial.players.map((player) => ({ ...player, is_ready: true })),
    })
    act(() => realtime.getSubscription('room:room-1')?.emit('publication', {
      data: { type: 'lobby.ready_changed', seq: 2, server_time: new Date().toISOString(), data: {} },
    }))
    await waitFor(() => {
      expect(start).toBeEnabled()
    })
  })

  it('does not expose Start to a guest', async () => {
    const initial = room('guest')
    vi.mocked(getRoom).mockResolvedValue({
      ...initial, players: initial.players.map((player) => ({ ...player, is_ready: true })),
    })
    renderLobby()
    await screen.findByRole('heading', { name: 'Викторина' })
    expect(screen.queryByRole('button', { name: 'Старт' })).not.toBeInTheDocument()
  })
})
