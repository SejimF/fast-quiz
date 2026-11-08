import { zodResolver } from '@hookform/resolvers/zod'
import { useId } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'

import type { QuizSettings } from '@/api/quizzes'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

import { applyServerErrors } from '../auth/serverErrors'

const schema = z.object({
  title: z.string().trim().min(1, 'Введите название').max(200, 'Не длиннее 200 символов'),
  description: z.string().trim().max(2000, 'Не длиннее 2000 символов'),
  default_time_limit_sec: z
    .number('Введите число')
    .int()
    .min(5, 'От 5 до 300 секунд')
    .max(300, 'От 5 до 300 секунд'),
  shuffle_questions: z.boolean(),
  shuffle_options: z.boolean(),
})

type FormValues = z.input<typeof schema>

const SERVER_FIELDS = [
  'title',
  'description',
  'default_time_limit_sec',
  'shuffle_questions',
  'shuffle_options',
] as const

interface Props {
  initial: QuizSettings
  onSave: (settings: QuizSettings) => Promise<unknown>
}

export function QuizSettingsForm({ initial, onSave }: Props) {
  const ids = useId()
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues>({
    resolver: zodResolver(schema),
    defaultValues: { ...initial, description: initial.description ?? '' },
  })

  const submit = handleSubmit(async (values) => {
    try {
      await onSave({ ...values, description: values.description || null })
    } catch (error) {
      applyServerErrors(error, setError, SERVER_FIELDS)
    }
  })

  return (
    <form className="flex flex-col gap-4" noValidate onSubmit={(event) => void submit(event)}>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${ids}-title`} className="text-sm font-medium">
          Название
        </label>
        <Input id={`${ids}-title`} aria-invalid={!!errors.title} {...register('title')} />
        {errors.title && <p className="text-sm text-red-600">{errors.title.message}</p>}
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${ids}-description`} className="text-sm font-medium">
          Описание
        </label>
        <Textarea id={`${ids}-description`} {...register('description')} />
        {errors.description && <p className="text-sm text-red-600">{errors.description.message}</p>}
      </div>
      <div className="flex flex-col gap-1">
        <label htmlFor={`${ids}-time`} className="text-sm font-medium">
          Время на вопрос, сек
        </label>
        <Input
          id={`${ids}-time`}
          type="number"
          className="w-32"
          aria-invalid={!!errors.default_time_limit_sec}
          {...register('default_time_limit_sec', { valueAsNumber: true })}
        />
        {errors.default_time_limit_sec && (
          <p className="text-sm text-red-600">{errors.default_time_limit_sec.message}</p>
        )}
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" {...register('shuffle_questions')} />
        Перемешивать вопросы
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" {...register('shuffle_options')} />
        Перемешивать варианты
      </label>
      {errors.root && <p className="text-sm text-red-600">{errors.root.message}</p>}
      <Button type="submit" variant="outline" className="self-start" disabled={isSubmitting}>
        Сохранить настройки
      </Button>
    </form>
  )
}
