import type { AnswerStatus, RoomResults } from '../../api/results'

export function prepareCharts(results: RoomResults, visibleIds?: ReadonlySet<string>) {
  const players = results.leaderboard.map((entry, index) => ({
    id: entry.user.id,
    name: entry.user.display_name,
    color: `hsl(${Math.round((index * 137.508) % 360)} 68% 38%)`,
    key: `player${index}`,
  })).filter((player) => !visibleIds || visibleIds.has(player.id))
  const scores = new Map(results.series.cumulative_score.map((series) => [series.user_id, series.points]))
  const rounds = results.rounds.map((round, index) => {
    const answers = new Map(round.answers.map((answer) => [answer.user_id, answer]))
    const score: Record<string, number> = {}
    const time: Record<string, number | null> = {}
    const statuses: Record<string, AnswerStatus> = {}
    for (const player of players) {
      const answer = answers.get(player.id)
      score[player.key] = scores.get(player.id)?.[index] ?? 0
      time[player.key] = answer?.time_ms == null ? null : answer.time_ms / 1000
      statuses[player.key] = answer?.status ?? 'no_answer'
    }
    return { question: round.index + 1, score, time, statuses }
  })
  return { players, rounds }
}
