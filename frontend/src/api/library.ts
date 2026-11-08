import { apiFetch } from './client'
import type { Category, Question, QuestionType } from './questions'

/** Library view (QuestionPublic on the backend): no correct answers, no explanation. */
export interface PublicQuestion {
  id: string
  author: { id: string; display_name: string }
  type: QuestionType
  text: string
  category: Category | null
  tags: string[]
  options: { id: string; text: string; position: number }[]
  time_limit_sec: number | null
  points: number
  created_at: string
}

export type LibrarySort = 'new' | 'old'

export interface LibraryFilters {
  category?: string
  tags?: string[]
  q?: string
  sort?: LibrarySort
}

export interface LibraryPage {
  items: PublicQuestion[]
  next_cursor: string | null
}

export function listLibrary(filters: LibraryFilters, cursor?: string): Promise<LibraryPage> {
  const params = new URLSearchParams()
  // Fixed order keeps URLs (and cache keys on both sides) stable.
  if (filters.category) params.set('category', filters.category)
  for (const tag of filters.tags ?? []) params.append('tags', tag)
  if (filters.q?.trim()) params.set('q', filters.q.trim())
  if (filters.sort && filters.sort !== 'new') params.set('sort', filters.sort)
  if (cursor) params.set('cursor', cursor)
  const query = params.toString()
  return apiFetch<LibraryPage>(`/library/questions${query ? `?${query}` : ''}`)
}

export function copyFromLibrary(questionId: string, quizId?: string): Promise<Question> {
  return apiFetch<Question>(`/library/questions/${questionId}/copy`, {
    method: 'POST',
    body: quizId ? { quiz_id: quizId } : {},
  })
}

/** "Европа, столицы ," → ["европа", "столицы"], as the backend normalizes tag names. */
export function parseTags(input: string): string[] {
  const tags = input
    .split(',')
    .map((tag) => tag.trim().toLowerCase())
    .filter(Boolean)
  return [...new Set(tags)]
}
