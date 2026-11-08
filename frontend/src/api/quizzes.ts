import { apiFetch } from './client'
import type { Question } from './questions'

export interface QuizSettings {
  title: string
  description: string | null
  default_time_limit_sec: number
  shuffle_questions: boolean
  shuffle_options: boolean
}

export interface Quiz extends QuizSettings {
  id: string
  author_id: string
  created_at: string
  updated_at: string
  questions: Question[]
}

export interface QuizCard {
  id: string
  title: string
  description: string | null
  question_count: number
  updated_at: string
}

export function listQuizzes(): Promise<QuizCard[]> {
  return apiFetch<QuizCard[]>('/quizzes')
}

export function createQuiz(input: Partial<QuizSettings> & { title: string }): Promise<Quiz> {
  return apiFetch<Quiz>('/quizzes', { method: 'POST', body: input })
}

export function getQuiz(id: string): Promise<Quiz> {
  return apiFetch<Quiz>(`/quizzes/${id}`)
}

export function updateQuiz(id: string, input: Partial<QuizSettings>): Promise<Quiz> {
  return apiFetch<Quiz>(`/quizzes/${id}`, { method: 'PATCH', body: input })
}

export function setQuizOrder(id: string, questionIds: string[]): Promise<Quiz> {
  return apiFetch<Quiz>(`/quizzes/${id}/questions`, {
    method: 'PUT',
    body: questionIds,
  })
}
