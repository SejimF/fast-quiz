import { apiFetch } from './client'

interface RealtimeToken {
  token: string
}

/** Centrifugo connection JWT; called by the SDK on connect and whenever the token expires. */
export async function fetchConnectionToken(): Promise<string> {
  return (await apiFetch<RealtimeToken>('/auth/centrifugo-token')).token
}
