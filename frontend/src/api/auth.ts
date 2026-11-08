import { useSession } from '../stores/session'
import { apiFetch, type AuthResponse } from './client'

export interface RegisterInput {
  email: string
  username: string
  display_name: string
  password: string
}

export interface LoginInput {
  login: string
  password: string
}

function remember(response: AuthResponse): AuthResponse {
  useSession.getState().setSession(response.user, response.access_token)
  return response
}

export async function register(input: RegisterInput): Promise<AuthResponse> {
  return remember(await apiFetch<AuthResponse>('/auth/register', { method: 'POST', body: input }))
}

export async function login(input: LoginInput): Promise<AuthResponse> {
  try {
    return remember(await apiFetch<AuthResponse>('/auth/login', { method: 'POST', body: input }))
  } catch (error) {
    useSession.getState().clear()
    throw error
  }
}

export async function logout(): Promise<void> {
  try {
    await apiFetch<undefined>('/auth/logout', { method: 'POST' })
  } finally {
    useSession.getState().clear()
  }
}
