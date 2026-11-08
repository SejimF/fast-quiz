import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link, useNavigate, useParams } from 'react-router'

import {
  createQuestion,
  getQuestion,
  updateQuestion,
  type QuestionInput,
} from '@/api/questions'

import { PublishControl } from './PublishControl'
import { QuestionForm } from './QuestionForm'

export function QuestionEditorPage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const existing = useQuery({
    queryKey: ['questions', 'detail', id],
    queryFn: () => getQuestion(id ?? ''),
    enabled: id !== undefined,
  })

  const save = useMutation({
    mutationFn: (input: QuestionInput) =>
      id === undefined ? createQuestion(input) : updateQuestion(id, input),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['questions'] })
      await navigate('/questions')
    },
  })

  if (id !== undefined && existing.isPending) {
    return <p className="p-8 text-slate-500">Загрузка…</p>
  }
  if (id !== undefined && existing.isError) {
    return <p className="p-8 text-red-600">Вопрос не найден</p>
  }

  return (
    <main className="mx-auto max-w-2xl p-8">
      <Link to="/questions" className="text-sm text-slate-600 underline">
        ← Мои вопросы
      </Link>
      <h1 className="my-4 text-2xl font-semibold">
        {id === undefined ? 'Новый вопрос' : 'Редактирование вопроса'}
      </h1>
      {existing.data && <PublishControl question={existing.data} />}
      <QuestionForm
        key={id ?? 'new'}
        initial={existing.data}
        onSubmit={(input) => save.mutateAsync(input)}
      />
    </main>
  )
}
