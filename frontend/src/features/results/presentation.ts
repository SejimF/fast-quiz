import type { AnswerStatus, ResultRound } from '../../api/results'

export const answerStatus = {
  correct: { label: 'Верно', className: 'bg-green-100 text-green-900', color: '#15803d' },
  partial: { label: 'Частично', className: 'bg-amber-100 text-amber-900', color: '#a16207' },
  wrong: { label: 'Неверно', className: 'bg-red-100 text-red-900', color: '#b91c1c' },
  no_answer: { label: 'Нет ответа', className: 'bg-slate-100 text-slate-700', color: '#64748b' },
} satisfies Record<AnswerStatus, { label: string; className: string; color: string }>

const seconds = new Intl.NumberFormat('ru-RU', { maximumFractionDigits: 2 })
export const percent = new Intl.NumberFormat('ru-RU', { style: 'percent', maximumFractionDigits: 1 })
export const gameDate = new Intl.DateTimeFormat('ru-RU', { dateStyle: 'medium', timeStyle: 'short' })

export function formatTime(ms: number | null) {
  return ms === null ? '—' : `${seconds.format(ms / 1000)} с`
}

export function formatAnswer(question: ResultRound['question'], value: string[] | string | null) {
  if (value === null) return 'Нет ответа'
  if (typeof value === 'string') return value
  const labels = new Map(question.options.map((option) => [option.id, option.text]))
  return value.map((part) => labels.get(part) ?? part).join(', ')
}
