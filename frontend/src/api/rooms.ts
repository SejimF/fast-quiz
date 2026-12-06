import { syncServerTime } from '../realtime/useServerClock'
import { apiFetch } from './client'

export interface LobbyPlayer {
  id: string
  display_name: string
  is_ready: boolean
}

export interface RoomState {
  id: string
  host_id: string
  code: string
  status: 'lobby' | 'countdown' | 'in_progress' | 'finished' | 'cancelled'
  settings: { title: string }
  players: LobbyPlayer[]
  countdown_starts_at: string | null
  seq: number
  server_time?: string
  current_round?: CurrentRound | null
  my_answer?: AcceptedAnswer | null
  my_result?: { is_correct: boolean; score: number; total_score: number; rank: number } | null
}

export interface CurrentRound {
  index: number
  total: number
  question: {
    type: 'single' | 'multiple' | 'text'
    text: string
    options: { id: string; text: string }[]
  }
  started_at: string
  deadline_at: string
  answered_count: number
  player_total: number
  review: { correct: string[]; explanation: string | null; next_at: string | null } | null
}

export interface AcceptedAnswer {
  round_index: number
  response_time_ms: number
}

export type RoundAnswer = { option_ids: string[] } | { text: string }

export function submitAnswer(roomId: string, index: number, body: RoundAnswer) {
  return apiFetch<AcceptedAnswer>(`/rooms/${roomId}/rounds/${index}/answer`, {
    method: 'POST', body,
  })
}

export interface Invite {
  id: string
  room_id: string
  code: string
  quiz_title: string
  host: { display_name: string }
}

export interface InviteRecipient {
  id: string
  username: string
  display_name: string
}

export function createRoom(quizId: string) {
  return apiFetch<RoomState>('/rooms', { method: 'POST', body: { quiz_id: quizId } })
}

export async function getRoom(id: string) {
  const room = await apiFetch<RoomState>(`/rooms/${id}`)
  if (room.server_time) syncServerTime(room.server_time)
  return room
}

export function findRoom(code: string) {
  return apiFetch<{ id: string; quiz_title: string }>(`/rooms/by-code/${encodeURIComponent(code)}`)
}

export function updateRoom(id: string, action: string, body?: unknown) {
  return apiFetch<RoomState>(`/rooms/${id}/${action}`, { method: 'POST', body })
}

export function kickPlayer(id: string, playerId: string) {
  return apiFetch<RoomState>(`/rooms/${id}/players/${playerId}`, { method: 'DELETE' })
}

export async function fetchRoomToken(id: string) {
  return (await apiFetch<{ token: string }>(`/rooms/${id}/subscription-token`)).token
}

export function listInvites() {
  return apiFetch<Invite[]>('/invites')
}

export function acceptInvite(id: string) {
  return apiFetch<RoomState>(`/invites/${id}/accept`, { method: 'POST' })
}

export function declineInvite(id: string) {
  return apiFetch<undefined>(`/invites/${id}/decline`, { method: 'POST' })
}

export function searchRecipients(query: string) {
  return apiFetch<InviteRecipient[]>(`/users/search?q=${encodeURIComponent(query)}`)
}

export function invitePlayer(roomId: string, userId: string) {
  return apiFetch<Invite[]>(`/rooms/${roomId}/invites`, {
    method: 'POST', body: { user_ids: [userId] },
  })
}
