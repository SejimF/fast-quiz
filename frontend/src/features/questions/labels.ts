import type { QuestionType } from '@/api/questions'

export const TYPE_LABELS: Record<QuestionType, string> = {
  single: 'Один ответ',
  multiple: 'Несколько ответов',
  text: 'Текстовый ответ',
}

export const QUESTION_TYPES = Object.keys(TYPE_LABELS) as QuestionType[]
