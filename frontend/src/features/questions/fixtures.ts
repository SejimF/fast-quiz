import type { Question } from '../../api/questions'

export const CATEGORY = {
  id: '01900000-0000-7000-8000-0000000000c1',
  name: 'Базы данных',
  slug: 'базы данных',
  is_system: false,
}

export function question(overrides: Partial<Question> = {}): Question {
  return {
    id: '01900000-0000-7000-8000-0000000000a1',
    author_id: '01900000-0000-7000-8000-000000000001',
    type: 'multiple',
    text: 'Какие из этих СУБД реляционные?',
    explanation: null,
    category: CATEGORY,
    tags: ['sql'],
    options: [
      { id: 'o1', text: 'PostgreSQL', is_correct: true, position: 0 },
      { id: 'o2', text: 'MongoDB', is_correct: false, position: 1 },
    ],
    text_answers: [],
    text_check: null,
    time_limit_sec: null,
    points: 1000,
    is_public: false,
    created_at: '2026-11-08T12:00:00Z',
    updated_at: '2026-11-08T12:00:00Z',
    ...overrides,
  }
}
