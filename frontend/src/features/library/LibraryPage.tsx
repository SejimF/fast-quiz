import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { useEffect, useId, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { listCategories } from '@/api/catalog'
import { refreshSession } from '@/api/client'
import {
  listLibrary,
  parseTags,
  type LibraryFilters,
  type LibrarySort,
  type PublicQuestion,
} from '@/api/library'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { useSession } from '@/stores/session'

import { TYPE_LABELS } from '../questions/labels'
import { AddToQuizButton } from './AddToQuizButton'

const SELECT_CLASS = 'h-9 rounded-md border border-slate-300 px-2'

export function LibraryPage() {
  const ids = useId()
  const [searchParams] = useSearchParams()
  const quizId = searchParams.get('quiz') ?? undefined
  const status = useSession((state) => state.status)
  const [filters, setFilters] = useState<LibraryFilters>({})
  const [category, setCategory] = useState('')
  const [tags, setTags] = useState('')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState<LibrarySort>('new')

  useEffect(() => {
    // Guests may browse; a signed-in user reloading the page gets the session back.
    if (status === 'unknown') void refreshSession()
  }, [status])

  const categories = useQuery({ queryKey: ['categories', 'all'], queryFn: listCategories })
  const library = useInfiniteQuery({
    queryKey: ['library', filters],
    queryFn: ({ pageParam }) => listLibrary(filters, pageParam),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  })
  const items = library.data?.pages.flatMap((page) => page.items) ?? []

  return (
    <main className="mx-auto max-w-4xl p-8">
      <div className="mb-6 flex items-center justify-between">
        <h1 className="text-2xl font-semibold">Библиотека вопросов</h1>
        {quizId ? (
          <Link to={`/quizzes/${quizId}/edit`} className="text-sm underline">
            ← К тесту
          </Link>
        ) : (
          <Link to="/" className="text-sm underline">
            На главную
          </Link>
        )}
      </div>

      <form
        className="mb-6 flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault()
          setFilters({
            category: category || undefined,
            tags: parseTags(tags),
            q: search,
            sort,
          })
        }}
      >
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-category`} className="text-sm">
            Категория
          </label>
          <select
            id={`${ids}-category`}
            className={SELECT_CLASS}
            value={category}
            onChange={(event) => {
              setCategory(event.target.value)
            }}
          >
            <option value="">Все</option>
            {categories.data?.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-tags`} className="text-sm">
            Тэги через запятую
          </label>
          <Input
            id={`${ids}-tags`}
            value={tags}
            onChange={(event) => {
              setTags(event.target.value)
            }}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-q`} className="text-sm">
            Поиск
          </label>
          <Input
            id={`${ids}-q`}
            value={search}
            onChange={(event) => {
              setSearch(event.target.value)
            }}
          />
        </div>
        <div className="flex flex-col gap-1">
          <label htmlFor={`${ids}-sort`} className="text-sm">
            Сортировка
          </label>
          <select
            id={`${ids}-sort`}
            className={SELECT_CLASS}
            value={sort}
            onChange={(event) => {
              setSort(event.target.value as LibrarySort)
            }}
          >
            <option value="new">Сначала новые</option>
            <option value="old">Сначала старые</option>
          </select>
        </div>
        <Button type="submit" variant="outline">
          Найти
        </Button>
      </form>

      {library.isPending && <p className="text-slate-500">Загрузка…</p>}
      {library.isError && <p className="text-red-600">Не удалось загрузить библиотеку</p>}
      {library.isSuccess && items.length === 0 && (
        <p className="text-slate-500">Ничего не найдено</p>
      )}
      <ul className="flex flex-col gap-3">
        {items.map((item) => (
          <QuestionCard
            key={item.id}
            question={item}
            action={
              status === 'authenticated' ? (
                <AddToQuizButton questionId={item.id} quizId={quizId} />
              ) : (
                <Link to="/login" className="text-sm underline">
                  Войдите, чтобы добавить
                </Link>
              )
            }
          />
        ))}
      </ul>
      {library.hasNextPage && (
        <LoadMore
          loading={library.isFetchingNextPage}
          onLoad={() => {
            void library.fetchNextPage()
          }}
        />
      )}
    </main>
  )
}

function QuestionCard({
  question,
  action,
}: {
  question: PublicQuestion
  action: React.ReactNode
}) {
  return (
    <li className="flex flex-col gap-2 rounded-md border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-4">
        <p className="font-medium">{question.text}</p>
        {action}
      </div>
      <ul className="list-disc pl-5 text-sm text-slate-700">
        {question.options.map((option) => (
          <li key={option.id}>{option.text}</li>
        ))}
      </ul>
      <div className="flex flex-wrap items-center gap-2 text-sm text-slate-500">
        <span>{TYPE_LABELS[question.type]}</span>
        {question.category && <span>{question.category.name}</span>}
        {question.tags.map((tag) => (
          <Badge key={tag} variant="secondary">
            {tag}
          </Badge>
        ))}
        <span>Автор: {question.author.display_name}</span>
      </div>
    </li>
  )
}

/** Infinite scroll: loads when the sentinel is visible; the button is the fallback. */
function LoadMore({ loading, onLoad }: { loading: boolean; onLoad: () => void }) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const node = ref.current
    if (!node || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) onLoad()
    })
    observer.observe(node)
    return () => {
      observer.disconnect()
    }
  }, [onLoad])

  return (
    <div ref={ref} className="mt-4 flex justify-center">
      <Button type="button" variant="outline" disabled={loading} onClick={onLoad}>
        Показать ещё
      </Button>
    </div>
  )
}
