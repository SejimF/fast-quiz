import { apiFetch } from './client'

export type QuestionType = 'single' | 'multiple' | 'text'

export interface Category {
  id: string
  name: string
  slug: string
  is_system: boolean
}

export interface Option {
  id: string
  text: string
  is_correct: boolean
  position: number
}

export interface TextCheck {
  case_sensitive: boolean
  fuzzy_distance: number
}

/** Author view (QuestionWithAnswers on the backend): includes correct answers. */
export interface Question {
  id: string
  author_id: string
  type: QuestionType
  text: string
  explanation: string | null
  category: Category | null
  tags: string[]
  options: Option[]
  text_answers: string[]
  text_check: TextCheck | null
  time_limit_sec: number | null
  points: number
  is_public: boolean
  created_at: string
  updated_at: string
}

export interface QuestionInput {
  type: QuestionType
  text: string
  explanation: string | null
  category: { id: string } | { name: string } | null
  tags: string[]
  options: { text: string; is_correct: boolean }[]
  text_answers: string[]
  text_check?: TextCheck
  time_limit_sec: number | null
  points: number
}

export interface QuestionFilters {
  type?: QuestionType
  category?: string
  tag?: string
  q?: string
}

export interface QuestionPage {
  items: Question[]
  total: number
}

export function listMyQuestions(filters: QuestionFilters): Promise<QuestionPage> {
  const params = new URLSearchParams()
  // Fixed order keeps URLs (and cache keys on both sides) stable.
  for (const key of ['type', 'category', 'tag', 'q'] as const) {
    const value = filters[key]?.trim()
    if (value) params.set(key, value)
  }
  const query = params.toString()
  return apiFetch<QuestionPage>(`/questions/mine${query ? `?${query}` : ''}`)
}

export function getQuestion(id: string): Promise<Question> {
  return apiFetch<Question>(`/questions/${id}`)
}

export function createQuestion(input: QuestionInput): Promise<Question> {
  return apiFetch<Question>('/questions', { method: 'POST', body: input })
}

export function updateQuestion(id: string, input: QuestionInput): Promise<Question> {
  return apiFetch<Question>(`/questions/${id}`, { method: 'PATCH', body: input })
}

export function deleteQuestion(id: string): Promise<void> {
  return apiFetch<undefined>(`/questions/${id}`, { method: 'DELETE' })
}

export function setQuestionPublic(id: string, isPublic: boolean): Promise<Question> {
  return apiFetch<Question>(`/questions/${id}/${isPublic ? 'publish' : 'unpublish'}`, {
    method: 'POST',
  })
}
