import { useEffect } from 'react'
import { Navigate, Outlet, useLocation } from 'react-router'

import { refreshSession } from '../api/client'
import { useSession } from '../stores/session'

/** Guards nested routes. On a fresh page load it first tries to restore the session. */
export function RequireAuth() {
  const status = useSession((state) => state.status)
  const location = useLocation()

  useEffect(() => {
    if (status === 'unknown') void refreshSession()
  }, [status])

  if (status === 'unknown') {
    return <p className="p-8 text-center text-slate-500">Загрузка…</p>
  }
  if (status === 'anonymous') {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  return <Outlet />
}
