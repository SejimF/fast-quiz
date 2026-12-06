import { useMutation, useQuery } from '@tanstack/react-query'
import { Link, useNavigate } from 'react-router'

import { logout } from '../../api/auth'
import { createQuiz, listQuizzes } from '../../api/quizzes'
import { createRoom } from '../../api/rooms'
import { Button } from '../../components/ui/button'
import { useSession } from '../../stores/session'

export function HomePage() {
  const user = useSession((state) => state.user)
  const navigate = useNavigate()
  const quizzes = useQuery({
    queryKey: ['quizzes', 'mine'],
    queryFn: listQuizzes,
  })
  const create = useMutation({
    mutationFn: () => createQuiz({ title: 'Новый тест' }),
    onSuccess: (quiz) => navigate(`/quizzes/${quiz.id}/edit`),
  })

  const room = useMutation({
    mutationFn: createRoom,
    onSuccess: (state) => navigate(`/rooms/${state.id}`),
  })

  async function handleLogout() {
    try {
      await logout()
    } finally {
      await navigate('/login', { replace: true })
    }
  }

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-8 p-8">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-semibold text-slate-900">Привет, {user?.display_name}</h1>
        <Link to="/questions" className="underline">
          Мои вопросы
        </Link>
        <Link to="/library" className="underline">
          Библиотека
        </Link>
        <Link to="/history" className="underline">История игр</Link>
        <button
          type="button"
          onClick={() => void handleLogout()}
          className="rounded-md border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-100"
        >
          Выйти
        </button>
      </header>

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Мои тесты</h2>
          <Button
            type="button"
            disabled={create.isPending}
            onClick={() => {
              create.mutate()
            }}
          >
            Создать тест
          </Button>
        </div>
        {create.isError && <p className="text-sm text-red-600">Не удалось создать тест</p>}
        {room.isError && <p role="alert">Не удалось создать комнату</p>}
        {quizzes.isPending && <p className="text-slate-500">Загрузка…</p>}
        {quizzes.isError && <p className="text-red-600">Не удалось загрузить тесты</p>}
        {quizzes.data?.length === 0 && <p className="text-slate-500">Тестов пока нет</p>}
        <ul className="flex flex-col gap-2">
          {quizzes.data?.map((quiz) => (
            <li
              key={quiz.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-slate-200 bg-white p-3"
            >
              <Link to={`/quizzes/${quiz.id}/edit`} className="font-medium underline">
                {quiz.title}
              </Link>
              <span className="text-sm text-slate-500">Вопросов: {quiz.question_count}</span>
              <Button type="button" variant="outline" disabled={room.isPending || quiz.question_count === 0}
                onClick={() => {
                  room.mutate(quiz.id)
                }}>Создать комнату</Button>
            </li>
          ))}
        </ul>
      </section>
    </main>
  )
}
