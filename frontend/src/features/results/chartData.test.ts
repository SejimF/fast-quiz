import { describe, expect, it } from 'vitest'

import { prepareCharts } from './chartData'
import { resultsFixture } from './fixtures'

describe('result chart series', () => {
  it.each([1, 50])('builds scores and response times for %i players', (size) => {
    const { players, rounds } = prepareCharts(resultsFixture(size))
    expect(players).toHaveLength(size)
    expect(new Set(players.map((player) => player.key)).size).toBe(size)
    expect(Object.keys(rounds[0]?.score ?? {})).toHaveLength(size)
    expect(rounds[0]?.score.player0).toBe(100)
    expect(rounds[0]?.time.player0).toBe(1.2)
    if (size === 50) {
      expect(rounds[0]?.score.player49).toBe(0)
      expect(rounds[0]?.time.player49).toBeNull()
      expect(rounds[0]?.statuses.player3).toBe('no_answer')
    }
  })

  it('uses the same color and series key when filtering a player', () => {
    const results = resultsFixture(50)
    const full = prepareCharts(results)
    const filtered = prepareCharts(results, new Set(['player-8']))
    expect(filtered.players).toEqual([full.players[8]])
    expect(filtered.rounds[0]?.score).toEqual({ player8: 0 })
  })
})
