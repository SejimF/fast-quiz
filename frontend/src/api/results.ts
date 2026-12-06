import { apiFetch } from './client'

export type AnswerStatus = 'correct' | 'partial' | 'wrong' | 'no_answer'

export interface FinishedRoom {
  id: string
  quiz_title: string
  started_at: string
  finished_at: string
}

export interface HistoryItem extends FinishedRoom {
  rank: number
  score: number
}

export interface LeaderboardEntry {
  rank: number
  user: { id: string; display_name: string }
  score: number
  correct: number
  partial: number
  wrong: number
  no_answer: number
  avg_time_ms: number | null
}

export interface ResultAnswer {
  user_id: string
  status: AnswerStatus
  value: string[] | string | null
  time_ms: number | null
  score: number
}

export interface ResultRound {
  index: number
  question: {
    text: string
    type: 'single' | 'multiple' | 'text'
    options: { id: string; text: string }[]
    correct: string[]
    explanation: string | null
  }
  answers: ResultAnswer[]
  stats: { correct_ratio: number; avg_time_ms: number | null }
}

export interface RoomResults {
  room: FinishedRoom
  leaderboard: LeaderboardEntry[]
  rounds: ResultRound[]
  series: { cumulative_score: { user_id: string; points: number[] }[] }
}

export function getResults(roomId: string) {
  return apiFetch<RoomResults>(`/rooms/${roomId}/results`)
}

export function getHistory() {
  return apiFetch<HistoryItem[]>('/rooms/history')
}
