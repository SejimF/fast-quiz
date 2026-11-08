import type { Quiz } from '../../api/quizzes'
import { question } from '../questions/fixtures'

export const QUIZ_ID = '01900000-0000-7000-8000-0000000000f1'

export const Q1 = question({ id: 'q1', text: 'Первый вопрос' })
export const Q2 = question({ id: 'q2', text: 'Второй вопрос' })
export const Q3 = question({ id: 'q3', text: 'Третий вопрос' })

export function quiz(overrides: Partial<Quiz> = {}): Quiz {
  return {
    id: QUIZ_ID,
    author_id: '01900000-0000-7000-8000-000000000001',
    title: 'История',
    description: null,
    default_time_limit_sec: 30,
    shuffle_questions: false,
    shuffle_options: true,
    created_at: '2026-11-08T12:00:00Z',
    updated_at: '2026-11-08T12:00:00Z',
    questions: [Q1, Q2, Q3],
    ...overrides,
  }
}
