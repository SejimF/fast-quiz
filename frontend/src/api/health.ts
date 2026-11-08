export type BackendStatus = 'loading' | 'ok' | 'unavailable'

// Same-origin path: the Vite dev server (and Nginx in prod) forwards it to the backend.
const HEALTH_URL = '/healthz'

export async function fetchBackendHealth(signal?: AbortSignal): Promise<BackendStatus> {
  try {
    const response = await fetch(HEALTH_URL, { signal })
    return response.ok ? 'ok' : 'unavailable'
  } catch {
    return 'unavailable'
  }
}
