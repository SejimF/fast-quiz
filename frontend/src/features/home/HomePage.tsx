import { Link, useNavigate } from 'react-router'

import { logout } from '../../api/auth'
import { useSession } from '../../stores/session'

export function HomePage() {
  const user = useSession((state) => state.user)
  const navigate = useNavigate()

  async function handleLogout() {
    try {
      await logout()
    } finally {
      await navigate('/login', { replace: true })
    }
  }

  return (
    <main className="mx-auto flex max-w-3xl items-center justify-between p-8">
      <h1 className="text-2xl font-semibold text-slate-900">Привет, {user?.display_name}</h1>
      <Link to="/questions" className="underline">
        Мои вопросы
      </Link>
      <button
        type="button"
        onClick={() => void handleLogout()}
        className="rounded-md border border-slate-300 px-4 py-2 text-slate-700 hover:bg-slate-100"
      >
        Выйти
      </button>
    </main>
  )
}
