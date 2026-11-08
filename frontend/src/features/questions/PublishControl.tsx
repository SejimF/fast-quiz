import { useMutation, useQueryClient } from '@tanstack/react-query'

import { ApiError } from '@/api/client'
import { setQuestionPublic, type Question } from '@/api/questions'
import { Button } from '@/components/ui/button'

export function PublishControl({ question }: { question: Question }) {
  const queryClient = useQueryClient()
  const toggle = useMutation({
    mutationFn: (isPublic: boolean) => setQuestionPublic(question.id, isPublic),
    onSuccess: async (updated) => {
      queryClient.setQueryData(['questions', 'detail', question.id], updated)
      await queryClient.invalidateQueries({ queryKey: ['questions', 'mine'] })
      await queryClient.invalidateQueries({ queryKey: ['library'] })
    },
  })
  const needsCategory = toggle.error instanceof ApiError && 'category' in toggle.error.fields

  return (
    <section className="mb-6 flex flex-col gap-2 rounded-md border border-slate-200 p-4">
      <div className="flex items-center justify-between gap-4">
        <p className="text-sm">
          {question.is_public ? 'Вопрос в библиотеке' : 'Вопрос виден только вам'}
        </p>
        <Button
          type="button"
          variant="outline"
          disabled={toggle.isPending}
          onClick={() => {
            toggle.mutate(!question.is_public)
          }}
        >
          {question.is_public ? 'Снять с публикации' : 'Опубликовать'}
        </Button>
      </div>
      {needsCategory && (
        <p className="text-sm text-red-600">
          Чтобы опубликовать вопрос, выберите категорию и сохраните
        </p>
      )}
      {toggle.isError && !needsCategory && (
        <p className="text-sm text-red-600">Не удалось изменить публикацию</p>
      )}
    </section>
  )
}
