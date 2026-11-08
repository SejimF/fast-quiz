import { useEffect, useState } from 'react'

import { fetchBackendHealth, type BackendStatus as Status } from '../api/health'

const LABELS: Record<Status, string> = {
  loading: 'Проверяем бэкенд…',
  ok: 'Бэкенд: ok',
  unavailable: 'Бэкенд недоступен',
}

export function BackendStatus() {
  const [status, setStatus] = useState<Status>('loading')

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
    <p
      role="status"
      className={`text-xs ${status === 'unavailable' ? 'text-red-600' : 'text-slate-400'}`}
    >
      {LABELS[status]}
    </p>
  )
}
