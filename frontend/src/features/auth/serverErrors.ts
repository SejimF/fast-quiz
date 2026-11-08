import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'

import { ApiError } from '../../api/client'

const GENERIC = 'Не удалось выполнить запрос. Попробуйте ещё раз'

/** Put backend VALIDATION_ERROR messages next to their fields, anything else on the form. */
export function applyServerErrors<T extends FieldValues>(
  error: unknown,
  setError: UseFormSetError<T>,
  fieldNames: readonly Path<T>[],
  takenMessages: Partial<Record<Path<T>, string>> = {},
): void {
  if (!(error instanceof ApiError)) {
    setError('root', { message: GENERIC })
    return
  }
  let placed = false
  for (const [field, message] of Object.entries(error.fields)) {
    const name = fieldNames.find((candidate) => candidate === field)
    if (!name) continue
    const text = message === 'taken' ? (takenMessages[name] ?? 'Уже занято') : message
    setError(name, { message: text })
    placed = true
  }
  if (!placed) setError('root', { message: error.message || GENERIC })
}
