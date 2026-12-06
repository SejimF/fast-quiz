import type { AnswerStatus, RoomResults } from '../../api/results'

export function resultsFixture(playerCount: number): RoomResults {
  const started = '2026-12-06T10:00:00Z'
  const finished = '2026-12-06T10:05:00Z'
  const statuses: AnswerStatus[] = ['correct', 'partial', 'wrong', 'no_answer']
  const leaderboard = Array.from({ length: playerCount }, (_, index) => ({
    rank: index + 1,
    user: { id: `player-${index}`, display_name: `Игрок ${index + 1}` },
    score: index < 3 ? 100 - index * 30 : 0,
    correct: index === 0 ? 1 : 0,
    partial: index === 1 ? 1 : 0,
    wrong: index === 2 ? 1 : 0,
    no_answer: index >= 3 ? 1 : 0,
    avg_time_ms: index < 3 ? 1200 + index * 100 : null,
  }))
  return {
    room: { id: 'room-1', quiz_title: 'Викторина', started_at: started, finished_at: finished },
    leaderboard,
    rounds: [{
      index: 0,
      question: {
        text: 'Столица России?', type: 'single',
        options: [{ id: 'm', text: 'Москва' }, { id: 'k', text: 'Казань' }],
        correct: ['m'], explanation: null,
      },
      answers: leaderboard.map((player, index) => ({
        user_id: player.user.id, status: statuses[Math.min(index, statuses.length - 1)] ?? 'no_answer',
        value: index < 3 ? [index === 0 ? 'm' : 'k'] : null,
        time_ms: player.avg_time_ms, score: player.score,
      })),
      stats: { correct_ratio: 1 / playerCount, avg_time_ms: 1300 },
    }],
    series: {
      cumulative_score: leaderboard.map((player) => ({ user_id: player.user.id, points: [player.score] })),
    },
  }
}
