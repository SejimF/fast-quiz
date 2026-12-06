import type { LeaderboardEntry, ResultRound } from '../../api/results'
import { answerStatus, formatAnswer, formatTime } from './presentation'

export function AnswerMatrix({
  rounds, players,
}: { rounds: ResultRound[]; players: LeaderboardEntry[] }) {
  return (
    <div className="overflow-x-auto rounded-lg border border-slate-300" tabIndex={0}
      role="region" aria-label="Матрица ответов игроков">
      <table className="w-full border-separate border-spacing-0 bg-white text-left text-sm">
        <thead className="bg-slate-100">
          <tr>
            <th scope="col" className="sticky left-0 z-10 bg-slate-100 px-3 py-2">Вопрос</th>
            {players.map(({ user }) => (
              <th scope="col" key={user.id} className="min-w-32 max-w-48 break-words px-3 py-2">
                {user.display_name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rounds.map((round) => {
            const byPlayer = new Map(round.answers.map((answer) => [answer.user_id, answer]))
            return (
              <tr key={round.index}>
                <th scope="row" className="sticky left-0 z-10 w-48 max-w-48 min-w-32 border-t border-slate-200 bg-white px-3 py-2 align-top">
                  {round.index + 1}. {round.question.text}
                </th>
                {players.map(({ user }) => {
                  const answer = byPlayer.get(user.id)
                  const status = answer?.status ?? 'no_answer'
                  return (
                    <td key={user.id} data-status={status}
                      className={`border-t border-slate-200 px-3 py-2 align-top ${answerStatus[status].className}`}>
                      {answer && status !== 'no_answer' ? (
                        <details>
                          <summary className="cursor-pointer">
                            {answerStatus[status].label} · {formatTime(answer.time_ms)}
                          </summary>
                          <p className="mt-1 break-words">{formatAnswer(round.question, answer.value)}</p>
                        </details>
                      ) : answerStatus.no_answer.label}
                    </td>
                  )
                })}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
