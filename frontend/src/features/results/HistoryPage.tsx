import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { getHistory } from '../../api/results'
import { useSession } from '../../stores/session'
import { gameDate } from './presentation'

export function HistoryPage() {
  const userId = useSession((state) => state.user?.id)
  const history = useQuery({ queryKey: ['room-history', userId], queryFn: getHistory })
  return (
    <main className="mx-auto max-w-3xl space-y-5 p-6">
      <Link to="/" className="underline">Мои тесты</Link>
      <h1 className="text-2xl font-semibold">История игр</h1>
      {history.isPending && <p role="status">Загружаем историю…</p>}
      {history.isError && <p role="alert">Не удалось загрузить историю игр</p>}
      {history.data?.length === 0 && <p>Завершённых игр пока нет.</p>}
      {history.data && history.data.length > 0 && (
        <ul className="divide-y divide-slate-200 rounded-lg border border-slate-300 bg-white">
          {history.data.map((game) => (
            <li key={game.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <Link to={`/rooms/${game.id}`} className="font-medium underline">{game.quiz_title}</Link>
                <p className="text-sm text-slate-700">
                  <time dateTime={game.finished_at}>{gameDate.format(new Date(game.finished_at))}</time>
                </p>
              </div>
              <span>{game.rank}-е место · {game.score} очков</span>
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}
