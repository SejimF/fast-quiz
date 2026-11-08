import { useSession, type User } from '../stores/session'

const API_URL: string = (import.meta.env.VITE_API_URL as string | undefined) ?? '/api/v1'

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message)
    this.name = 'ApiError'
  }
}

export interface ApiRequest {
  method?: string
  body?: unknown
}

export interface AuthResponse {
  user: User
  access_token: string
  token_type: 'bearer'
  expires_in: number
}

interface ErrorBody {
  error?: { code?: string; message?: string; details?: { fields?: Record<string, string> } }
}

async function toApiError(response: Response): Promise<ApiError> {
  const body = (await response.json().catch(() => ({}))) as ErrorBody
  const error = body.error ?? {}
  return new ApiError(
    response.status,
    error.code ?? 'ERROR',
    error.message ?? response.statusText,
    error.details?.fields ?? {},
  )
}

function send(path: string, request: ApiRequest): Promise<Response> {
  const headers = new Headers()
  const token = useSession.getState().accessToken
  if (token) headers.set('Authorization', `Bearer ${token}`)
  if (request.body !== undefined) headers.set('Content-Type', 'application/json')
  return fetch(`${API_URL}${path}`, {
    method: request.method ?? 'GET',
    headers,
    body: request.body === undefined ? undefined : JSON.stringify(request.body),
    credentials: 'same-origin', // the refresh cookie travels only to /api/v1/auth
  })
}

let refreshInFlight: Promise<boolean> | null = null

function isAuthResponse(value: unknown): value is AuthResponse {
  if (typeof value !== 'object' || value === null) return false
  const candidate = value as Partial<AuthResponse>
  return typeof candidate.access_token === 'string' && typeof candidate.user === 'object'
}

/** Rotate the refresh cookie for a new access token. Concurrent callers share one request. */
export function refreshSession(): Promise<boolean> {
  refreshInFlight ??= (async () => {
    try {
      const response = await send('/auth/refresh', { method: 'POST' })
      const body: unknown = response.ok ? await response.json() : null
      if (isAuthResponse(body)) {
        useSession.getState().setSession(body.user, body.access_token)
        return true
      }
    } catch {
      // network failure: treat as "no session"
    }
    useSession.getState().clear()
    return false
  })().finally(() => {
    refreshInFlight = null
  })
  return refreshInFlight
}

export async function apiFetch<T>(path: string, request: ApiRequest = {}): Promise<T> {
  let response = await send(path, request)
  const isAuthEndpoint = path.startsWith('/auth/')
  if (response.status === 401 && !isAuthEndpoint && (await refreshSession())) {
    response = await send(path, request)
  }
  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}
