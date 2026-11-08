import type { PublicQuestion } from '../../api/library'
import { CATEGORY } from '../questions/fixtures'

export function publicQuestion(overrides: Partial<PublicQuestion> = {}): PublicQuestion {
  return {
    id: '01900000-0000-7000-8000-0000000000b1',
    author: { id: '01900000-0000-7000-8000-000000000002', display_name: 'Bob' },
    type: 'single',
    text: 'Столица Франции?',
    category: CATEGORY,
    tags: ['европа'],
    options: [
      { id: 'o1', text: 'Париж', position: 0 },
      { id: 'o2', text: 'Лион', position: 1 },
    ],
    time_limit_sec: null,
    points: 1000,
    created_at: '2026-11-08T12:00:00Z',
    ...overrides,
  }
}
