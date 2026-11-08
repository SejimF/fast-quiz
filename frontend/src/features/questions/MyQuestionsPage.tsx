import { useQuery } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { Link } from 'react-router'

import { listCategories } from '@/api/catalog'
import { listMyQuestions, type QuestionFilters, type QuestionType } from '@/api/questions'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'

import { QUESTION_TYPES, TYPE_LABELS } from './labels'


const SELECT_CLASS = 'h-9 rounded-md border border-slate-300 px-2'

export function MyQuestionsPage() {
  const ids = useId()
  const [filters, setFilters] = useState<QuestionFilters>({})
  const [tag, setTag] = useState('')
  const [search, setSearch] = useState('')

  const categories = useQuery({ queryKey: ['categories', 'all'], queryFn: listCategories })
  const questions = useQuery({
    queryKey: ['questions', 'mine', filters],
    queryFn: () => listMyQuestions(filters),
  })

  return (
    <main className="mx-auto max-w-5xl p-8">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Мои вопросы</h1>
        <Link
          to="/questions/new"
          className="rounded-md bg-slate-900 px-4 py-2 text-sm text-white"
        >
          Новый вопрос
        </Link>
      </div>

      <form
        className="mb-6 flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          setFilters((current) => ({ ...current, tag, q: search }))
        }}
      >
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-type`} className="text-sm">
            Тип
          </label>
          <select
            id={`${ids}-type`}
            className={SELECT_CLASS}
            value={filters.type ?? ''}
            onChange={(event) => {
              const value = event.target.value as QuestionType | ''
              setFilters((current) => ({ ...current, type: value || undefined }))
            }}
          >
            <option value="">Все</option>
            {QUESTION_TYPES.map((value) => (
              <option key={value} value={value}>
                {TYPE_LABELS[value]}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-category`} className="text-sm">
            Категория
          </label>
          <select
            id={`${ids}-category`}
            className={SELECT_CLASS}
            value={filters.category ?? ''}
            onChange={(event) => {
              const value = event.target.value
              setFilters((current) => ({ ...current, category: value || undefined }))
            }}
          >
            <option value="">Все</option>
            {categories.data?.map((category) => (
              <option key={category.id} value={category.id}>
                {category.name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-tag`} className="text-sm">
            Тэг
          </label>
          <Input
            id={`${ids}-tag`}
            value={tag}
            onChange={(event) => {
              setTag(event.target.value)
            }}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-q`} className="text-sm">
            Поиск по тексту
          </label>
          <Input
            id={`${ids}-q`}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
            }}
          />
        </div>
        <Button type="submit" variant="outline">
          Найти
        </Button>
      </form>

      {questions.isPending && <p className="text-slate-500">Загрузка…</p>}
      {questions.isError && <p className="text-red-600">Не удалось загрузить вопросы</p>}
      {questions.data && questions.data.items.length === 0 && (
        <p className="text-slate-500">Вопросов пока нет</p>
      )}
      {questions.data && questions.data.items.length > 0 && (
        <>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Вопрос</TableHead>
                <TableHead>Тип</TableHead>
                <TableHead>Категория</TableHead>
                <TableHead>Тэги</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {questions.data.items.map((question) => (
                <TableRow key={question.id}>
                  <TableCell className="max-w-md truncate">
                    <Link to={`/questions/${question.id}`} className="underline">
                      {question.text}
                    </Link>
                    {question.is_public && <Badge className="ml-2">Публичный</Badge>}
                  </TableCell>
                  <TableCell>{TYPE_LABELS[question.type]}</TableCell>
                  <TableCell>{question.category?.name ?? '—'}</TableCell>
                  <TableCell className="flex flex-wrap gap-1">
                    {question.tags.map((name) => (
                      <Badge key={name} variant="secondary">
                        {name}
                      </Badge>
                    ))}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <p className="mt-3 text-sm text-slate-500">
            Всего: {questions.data.total}
          </p>
        </>
      )}
    </main>
  )
}
