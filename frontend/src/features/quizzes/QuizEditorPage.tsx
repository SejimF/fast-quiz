import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useParams } from 'react-router'

import { getQuiz, setQuizOrder, updateQuiz, type Quiz, type QuizSettings } from '@/api/quizzes'
import { Button, buttonVariants } from '@/components/ui/button'

import { AddQuestionDialog } from './AddQuestionDialog'
import { QuizSettingsForm } from './QuizSettingsForm'
import { SortableQuestions } from './SortableQuestions'

export function QuizEditorPage() {
  const { id = '' } = useParams()
  const queryClient = useQueryClient()
  const queryKey = ['quizzes', id]
  const quiz = useQuery({ queryKey, queryFn: () => getQuiz(id) })

  const order = useMutation({
    mutationFn: (ids: string[]) => setQuizOrder(id, ids),
    // Optimistic: the list moves at once and rolls back if the server refuses.
    onMutate: async (ids: string[]) => {
      await queryClient.cancelQueries({ queryKey })
      const previous = queryClient.getQueryData<Quiz>(queryKey)
      if (previous) {
        const byId = new Map(previous.questions.map((q) => [q.id, q]))
        const questions = ids.flatMap((qid) => byId.get(qid) ?? [])
        queryClient.setQueryData<Quiz>(queryKey, { ...previous, questions })
      }
      return { previous }
    },
    onError: (_error, _ids, context) => {
      if (context?.previous) queryClient.setQueryData(queryKey, context.previous)
    },
    onSuccess: (saved) => {
      queryClient.setQueryData(queryKey, saved)
      void queryClient.invalidateQueries({ queryKey: ['quizzes', 'mine'] })
    },
  })

  const settings = useMutation({
    mutationFn: (input: QuizSettings) => updateQuiz(id, input),
    onSuccess: (saved) => {
      queryClient.setQueryData(queryKey, saved)
      void queryClient.invalidateQueries({ queryKey: ['quizzes', 'mine'] })
    },
  })

  if (quiz.isPending) return <p className="p-8 text-slate-500">Загрузка…</p>
  if (quiz.isError) return <p className="p-8 text-red-600">Тест не найден</p>

  const ids = quiz.data.questions.map((q) => q.id)

  return (
    <main className="mx-auto flex max-w-3xl flex-col gap-8 p-8">
      <div className="flex items-center justify-between">
        <Link to="/" className="text-sm underline">
          ← Кабинет
        </Link>
        <Button type="button" disabled>
          Создать комнату
        </Button>
      </div>

      <QuizSettingsForm
        key={quiz.data.id}
        initial={quiz.data}
        onSave={(input) => settings.mutateAsync(input)}
      />

      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">Вопросы ({ids.length})</h2>
          <div className="flex gap-2">
            <Link
              to={`/library?quiz=${quiz.data.id}`}
              className={buttonVariants({ variant: 'outline' })}
            >
              Из библиотеки
            </Link>
            <AddQuestionDialog
              excludeIds={ids}
              onAdd={(qid) => {
                order.mutate([...ids, qid])
              }}
            />
          </div>
        </div>
        {order.isError && <p className="text-sm text-red-600">Не удалось сохранить порядок</p>}
        {ids.length === 0 && <p className="text-slate-500">В тесте пока нет вопросов</p>}
        <SortableQuestions
          questions={quiz.data.questions}
          onReorder={(next) => {
            order.mutate(next)
          }}
          onRemove={(qid) => {
            order.mutate(ids.filter((other) => other !== qid))
          }}
        />
      </section>
    </main>
  )
}
