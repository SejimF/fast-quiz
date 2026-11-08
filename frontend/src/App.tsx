import { useEffect, useState } from 'react'

import { fetchBackendHealth, type BackendStatus } from './api/health'

const LABELS: Record<BackendStatus, string> = {
  loading: 'Проверяем бэкенд…',
  ok: 'Бэкенд: ok',
  unavailable: 'Бэкенд недоступен',
}

export function App() {
  const [status, setStatus] = useState<BackendStatus>('loading')

  useEffect(() => {
    const controller = new AbortController()
    void fetchBackendHealth(controller.signal).then((result) => {
      if (!controller.signal.aborted) setStatus(result)
    })
    return () => {
      controller.abort()
    }
  }, [])

  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-slate-50">
      <h1 className="text-3xl font-semibold text-slate-900">Quiz</h1>
      <p
        role="status"
        className={status === 'unavailable' ? 'text-red-600' : 'text-slate-600'}
      >
        {LABELS[status]}
      </p>
    </main>
  )
}
