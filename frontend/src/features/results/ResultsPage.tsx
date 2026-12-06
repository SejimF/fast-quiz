import { useQuery } from '@tanstack/react-query'
import { lazy, Suspense } from 'react'
import { Link } from 'react-router'

import { getResults, type ResultRound, type RoomResults } from '../../api/results'
import { useSession } from '../../stores/session'
import { AnswerMatrix } from './AnswerMatrix'
import { answerStatus, formatAnswer, formatTime, gameDate, percent } from './presentation'

const ResultCharts = lazy(() => import('./ResultCharts'))

function MyAnswers({ rounds, userId }: { rounds: ResultRound[]; userId: string }) {
  return (
    <ol className="space-y-3">
      {rounds.map((round) => {
        const answer = round.answers.find((entry) => entry.user_id === userId)
        const status = answerStatus[answer?.status ?? 'no_answer']
        return (
          <li key={round.index} className="space-y-2 rounded-lg border border-slate-300 bg-white p-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <h3 className="font-semibold">{round.index + 1}. {round.question.text}</h3>
              <span className={`rounded px-2 py-1 text-sm ${status.className}`}>{status.label}</span>
            </div>
            <dl className="grid gap-1 text-sm sm:grid-cols-[auto_1fr] sm:gap-x-5">
              <dt className="font-medium">Ваш ответ</dt>
              <dd>{formatAnswer(round.question, answer?.value ?? null)}</dd>
              <dt className="font-medium">Верный ответ</dt>
              <dd>{formatAnswer(round.question, round.question.correct)}</dd>
              <dt className="font-medium">Время</dt>
              <dd>{formatTime(answer?.time_ms ?? null)}</dd>
              <dt className="font-medium">Очки</dt>
              <dd>{answer?.score ?? 0}</dd>
            </dl>
            {round.question.explanation && <p className="text-sm text-slate-700">{round.question.explanation}</p>}
          </li>
        )
      })}
    </ol>
  )
}

function Ranking({ entries, userId }: { entries: RoomResults['leaderboard']; userId: string }) {
  return (
    <section className="space-y-4">
      <h2 className="text-lg font-semibold">Рейтинг</h2>
      <ol aria-label="Пьедестал" className="grid gap-2 sm:grid-cols-3">
        {entries.slice(0, 3).map((entry) => (
          <li key={entry.user.id} className={`rounded-lg border p-4 ${entry.rank === 1
            ? 'border-amber-300 bg-amber-50' : 'border-slate-300 bg-white'}`}>
            <span className="text-sm text-slate-700">{entry.rank}-е место</span>
            <p className="break-words font-semibold">{entry.user.display_name}</p>
            <p>{entry.score} очков</p>
          </li>
        ))}
      </ol>
      <div className="overflow-x-auto rounded-lg border border-slate-300 bg-white">
        <table className="w-full text-left text-sm">
          <thead className="whitespace-nowrap bg-slate-100">
            <tr>
              {['Место', 'Игрок', 'Очки', 'Верно', 'Частично', 'Неверно', 'Без ответа', 'Среднее время'].map((label) => (
                <th key={label} scope="col" className="px-3 py-2">{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <tr key={entry.user.id} className={`border-t border-slate-200 ${entry.user.id === userId ? 'bg-blue-50' : ''}`}>
                <td className="px-3 py-2">{entry.rank}</td>
                <th scope="row" className="min-w-24 px-3 py-2 font-medium">{entry.user.display_name}</th>
                {[entry.score, entry.correct, entry.partial, entry.wrong, entry.no_answer, formatTime(entry.avg_time_ms)].map((value, index) => (
                  <td key={index} className="whitespace-nowrap px-3 py-2">{value}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  )
}

export function ResultsPage({ roomId }: { roomId: string }) {
  const userId = useSession((state) => state.user?.id)
  const results = useQuery({ queryKey: ['room-results', roomId, userId], queryFn: () => getResults(roomId) })
  return (
    <main className="mx-auto max-w-6xl space-y-8 p-4 sm:p-8">
      <nav className="flex flex-wrap gap-4">
        <Link className="underline" to="/">Мои тесты</Link>
        <Link className="underline" to="/history">История игр</Link>
      </nav>
      <header className="space-y-1">
        <h1 className="text-2xl font-semibold">Итоги игры</h1>
        {results.data && <p className="text-slate-700">
          {results.data.room.quiz_title} · {gameDate.format(new Date(results.data.room.finished_at))}
        </p>}
      </header>
      {results.isPending && <p role="status">Загружаем итоги…</p>}
      {results.isError && <p role="alert">Не удалось загрузить итоги</p>}
      {results.data && userId && (
        <>
          <Ranking entries={results.data.leaderboard} userId={userId} />
          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Мои ответы</h2>
            <MyAnswers rounds={results.data.rounds} userId={userId} />
          </section>
          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Ответы игроков</h2>
            <AnswerMatrix rounds={results.data.rounds} players={results.data.leaderboard} />
          </section>
          <Suspense fallback={<p role="status">Загружаем графики…</p>}>
            <ResultCharts results={results.data} />
          </Suspense>
          <section className="space-y-3">
            <h2 className="text-lg font-semibold">Сводка по вопросам</h2>
            <ul className="space-y-2 rounded-lg border border-slate-300 bg-white p-4">
              {results.data.rounds.map((round) => (
                <li key={round.index} className="grid gap-1 border-b border-slate-200 pb-2 last:border-b-0 sm:grid-cols-[1fr_auto_auto] sm:gap-4">
                  <span>{round.index + 1}. {round.question.text}</span>
                  <span>Верно: {percent.format(round.stats.correct_ratio)}</span>
                  <span>Среднее время: {formatTime(round.stats.avg_time_ms)}</span>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </main>
  )
}
