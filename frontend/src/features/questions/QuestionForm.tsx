import { zodResolver } from '@hookform/resolvers/zod'
import { useId } from 'react'
import { Controller, useFieldArray, useForm, useWatch, type FieldErrors } from 'react-hook-form'
import { z } from 'zod'

import type { Question, QuestionInput } from '@/api/questions'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Textarea } from '@/components/ui/textarea'

import { applyServerErrors } from '../auth/serverErrors'
import { CategoryCombobox } from './CategoryCombobox'
import { QUESTION_TYPES, TYPE_LABELS } from './labels'
import { TagsInput } from './TagsInput'


const MIN_OPTIONS = 2
const MAX_OPTIONS = 10
const MAX_ANSWERS = 20

// Mirrors the backend integrity rules (docs/SPEC.md, section 3); the server stays authoritative.
const schema = z
  .object({
    type: z.enum(['single', 'multiple', 'text']),
    text: z.string().trim().min(1, 'Введите текст вопроса').max(2000, 'Не длиннее 2000 символов'),
    explanation: z.string().max(2000, 'Не длиннее 2000 символов'),
    category: z.object({ id: z.string().optional(), name: z.string() }).nullable(),
    tags: z.array(z.string()),
    options: z.array(z.object({ text: z.string(), is_correct: z.boolean() })),
    text_answers: z.array(z.object({ value: z.string() })),
    case_sensitive: z.boolean(),
    fuzzy_distance: z.number().int().min(0).max(2),
    points: z.number({ error: 'Введите число' }).int().positive('Больше нуля'),
    time_limit_sec: z.union([z.literal(''), z.coerce.number().int().min(5).max(300)], {
      error: 'От 5 до 300 секунд или пусто',
    }),
  })
  .superRefine((value, ctx) => {
    if (value.type === 'text') {
      if (!value.text_answers.some((answer) => answer.value.trim())) {
        ctx.addIssue({
          code: 'custom',
          path: ['text_answers'],
          message: 'Добавьте хотя бы один допустимый ответ',
        })
      }
      return
    }
    const options = value.options
    const correct = options.filter((option) => option.is_correct).length
    let message: string | null = null
    if (options.length < MIN_OPTIONS) message = 'Нужно минимум два варианта'
    else if (options.some((option) => !option.text.trim())) message = 'Заполните все варианты'
    else if (value.type === 'single' && correct !== 1)
      message = 'Отметьте ровно один верный вариант'
    else if (value.type === 'multiple' && correct < 1)
      message = 'Отметьте хотя бы один верный вариант'
    if (message) ctx.addIssue({ code: 'custom', path: ['options'], message })
  })

type FormValues = z.input<typeof schema>
type Parsed = z.output<typeof schema>

const SERVER_FIELDS = [
  'type',
  'text',
  'explanation',
  'category',
  'tags',
  'options',
  'text_answers',
  'points',
  'time_limit_sec',
] as const

function toFormValues(question?: Question): FormValues {
  if (!question) {
    return {
      type: 'single',
      text: '',
      explanation: '',
      category: null,
      tags: [],
      options: [
        { text: '', is_correct: false },
        { text: '', is_correct: false },
      ],
      text_answers: [{ value: '' }],
      case_sensitive: false,
      fuzzy_distance: 0,
      points: 1000,
      time_limit_sec: '',
    }
  }
  return {
    type: question.type,
    text: question.text,
    explanation: question.explanation ?? '',
    category: question.category
      ? { id: question.category.id, name: question.category.name }
      : null,
    tags: question.tags,
    options: question.options.length
      ? question.options.map((o) => ({ text: o.text, is_correct: o.is_correct }))
      : [
          { text: '', is_correct: false },
          { text: '', is_correct: false },
        ],
    text_answers: question.text_answers.length
      ? question.text_answers.map((value) => ({ value }))
      : [{ value: '' }],
    case_sensitive: question.text_check?.case_sensitive ?? false,
    fuzzy_distance: question.text_check?.fuzzy_distance ?? 0,
    points: question.points,
    time_limit_sec: question.time_limit_sec ?? '',
  }
}

function toInput(values: Parsed): QuestionInput {
  const isText = values.type === 'text'
  const explanation = values.explanation.trim()
  const input: QuestionInput = {
    type: values.type,
    text: values.text,
    explanation: explanation || null,
    category: values.category
      ? values.category.id
        ? { id: values.category.id }
        : { name: values.category.name }
      : null,
    tags: values.tags,
    options: isText ? [] : values.options.map((o) => ({ text: o.text.trim(), is_correct: o.is_correct })),
    text_answers: isText
      ? values.text_answers.map((a) => a.value.trim()).filter(Boolean)
      : [],
    time_limit_sec: values.time_limit_sec === '' ? null : values.time_limit_sec,
    points: values.points,
  }
  if (isText) {
    input.text_check = {
      case_sensitive: values.case_sensitive,
      fuzzy_distance: values.fuzzy_distance,
    }
  }
  return input
}

function arrayError(errors: FieldErrors<FormValues>, name: 'options' | 'text_answers') {
  const error = errors[name]
  return error?.message ?? error?.root?.message
}

interface QuestionFormProps {
  initial?: Question
  onSubmit: (input: QuestionInput) => Promise<unknown>
}

export function QuestionForm({ initial, onSubmit }: QuestionFormProps) {
  const ids = useId()
  const {
    register,
    control,
    handleSubmit,

    setValue,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<FormValues, unknown, Parsed>({
    resolver: zodResolver(schema),
    defaultValues: toFormValues(initial),
  })
  const options = useFieldArray({ control, name: 'options' })
  const answers = useFieldArray({ control, name: 'text_answers' })
  const type = useWatch({ control, name: 'type' })
  const optionValues = useWatch({ control, name: 'options' })

  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(toInput(values))
    } catch (error) {
      applyServerErrors(error, setError, SERVER_FIELDS)
    }
  })

  return (
    <form noValidate onSubmit={(e) => void submit(e)} className="flex flex-col gap-5">
      <fieldset className="flex flex-col gap-2">
        <legend className="text-sm font-medium">Тип вопроса</legend>
        <div className="flex gap-4">
          {QUESTION_TYPES.map((value) => (
            <label key={value} className="flex items-center gap-2">
              <input type="radio" value={value} {...register('type')} />
              {TYPE_LABELS[value]}
            </label>
          ))}
        </div>
      </fieldset>

      <div className="flex flex-col gap-1">
        <label htmlFor={`${ids}-text`} className="text-sm font-medium">
          Текст вопроса
        </label>
        <Textarea
          id={`${ids}-text`}
          rows={3}
          aria-invalid={errors.text ? true : undefined}
          {...register('text')}
        />
        {errors.text && <p className="text-sm text-red-600">{errors.text.message}</p>}
      </div>

      {type !== 'text' ? (
        <fieldset className="flex flex-col gap-2">
          <legend className="text-sm font-medium">Варианты ответа</legend>
          {options.fields.map((field, index) => {
            const n = String(index + 1)
            const correctLabel = `Верный вариант ${n}`
            return (
              <div key={field.id} className="flex items-center gap-2">
                {type === 'single' ? (
                  <input
                    type="radio"
                    aria-label={correctLabel}
                    checked={optionValues[index]?.is_correct ?? false}
                    onChange={() => {
                      optionValues.forEach((_, i) => {
                        setValue(`options.${i}.is_correct`, i === index)
                      })
                    }}
                  />
                ) : (
                  <input
                    type="checkbox"
                    aria-label={correctLabel}
                    {...register(`options.${index}.is_correct`)}
                  />
                )}
                <Input aria-label={`Вариант ${n}`} {...register(`options.${index}.text`)} />
                <Button
                  type="button"
                  variant="ghost"
                  aria-label={`Удалить вариант ${n}`}
                  disabled={options.fields.length <= MIN_OPTIONS}
                  onClick={() => {
                    options.remove(index)
                  }}
                >
                  ✕
                </Button>
              </div>
            )
          })}
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={options.fields.length >= MAX_OPTIONS}
            onClick={() => {
              options.append({ text: '', is_correct: false })
            }}
          >
            Добавить вариант
          </Button>
          {arrayError(errors, 'options') && (
            <p role="alert" className="text-sm text-red-600">
              {arrayError(errors, 'options')}
            </p>
          )}
        </fieldset>
      ) : (
        <fieldset className="flex flex-col gap-2">
          <legend className="text-sm font-medium">Допустимые ответы</legend>
          {answers.fields.map((field, index) => {
            const n = String(index + 1)
            return (
              <div key={field.id} className="flex items-center gap-2">
                <Input
                  aria-label={`Допустимый ответ ${n}`}
                  {...register(`text_answers.${index}.value`)}
                />
                <Button
                  type="button"
                  variant="ghost"
                  aria-label={`Удалить ответ ${n}`}
                  disabled={answers.fields.length <= 1}
                  onClick={() => {
                    answers.remove(index)
                  }}
                >
                  ✕
                </Button>
              </div>
            )
          })}
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={answers.fields.length >= MAX_ANSWERS}
            onClick={() => {
              answers.append({ value: '' })
            }}
          >
            Добавить ответ
          </Button>
          <label className="flex items-center gap-2">
            <input type="checkbox" {...register('case_sensitive')} />
            Учитывать регистр
          </label>
          <label className="flex items-center gap-2">
            Допустимые опечатки
            <select {...register('fuzzy_distance', { valueAsNumber: true })}>
              <option value={0}>0</option>
              <option value={1}>1</option>
              <option value={2}>2</option>
            </select>
          </label>
          {arrayError(errors, 'text_answers') && (
            <p role="alert" className="text-sm text-red-600">
              {arrayError(errors, 'text_answers')}
            </p>
          )}
        </fieldset>
      )}

      <Controller
        control={control}
        name="category"
        render={({ field }) => (
          <CategoryCombobox
            value={field.value ?? null}
            onChange={field.onChange}
            error={errors.category?.message}
          />
        )}
      />
      <Controller
        control={control}
        name="tags"
        render={({ field }) => (
          <TagsInput value={field.value} onChange={field.onChange} error={errors.tags?.message} />
        )}
      />

      <div className="flex gap-4">
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-points`} className="text-sm font-medium">
            Очки
          </label>
          <Input
            id={`${ids}-points`}
            type="number"
            min={1}
            aria-invalid={errors.points ? true : undefined}
            {...register('points', { valueAsNumber: true })}
          />
          {errors.points && <p className="text-sm text-red-600">{errors.points.message}</p>}
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-time`} className="text-sm font-medium">
            Время, с
          </label>
          <Input
            id={`${ids}-time`}
            type="number"
            min={5}
            max={300}
            placeholder="Из настроек теста"
            aria-invalid={errors.time_limit_sec ? true : undefined}
            {...register('time_limit_sec')}
          />
          {errors.time_limit_sec && (
            <p className="text-sm text-red-600">{errors.time_limit_sec.message}</p>
          )}
        </div>
      </div>

      <div className="flex flex-col gap-1">
        <label htmlFor={`${ids}-explanation`} className="text-sm font-medium">
          Пояснение
        </label>
        <Textarea id={`${ids}-explanation`} rows={2} {...register('explanation')} />
        {errors.explanation && (
          <p className="text-sm text-red-600">{errors.explanation.message}</p>
        )}
      </div>

      {errors.root && (
        <p role="alert" className="text-sm text-red-600">
          {errors.root.message}
        </p>
      )}
      <Button type="submit" disabled={isSubmitting} className="self-start">
        Сохранить
      </Button>
    </form>
  )
}
