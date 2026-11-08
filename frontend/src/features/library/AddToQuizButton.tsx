import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'

import { copyFromLibrary } from '@/api/library'
import { listQuizzes } from '@/api/quizzes'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'

interface Props {
  questionId: string
  /** From /library?quiz=: add straight there; otherwise ask which quiz. */
  quizId?: string
}

export function AddToQuizButton({ questionId, quizId }: Props) {
  const queryClient = useQueryClient()
  const [open, setOpen] = useState(false)
  const copy = useMutation({
    mutationFn: (target: string) => copyFromLibrary(questionId, target),
    onSuccess: async () => {
      setOpen(false)
      await queryClient.invalidateQueries({ queryKey: ['quizzes'] })
      await queryClient.invalidateQueries({ queryKey: ['questions'] })
    },
  })
  const quizzes = useQuery({
    queryKey: ['quizzes', 'mine'],
    queryFn: listQuizzes,
    enabled: open,
  })

  if (copy.isSuccess) return <span className="text-sm text-green-700">Добавлено</span>

  const error = copy.isError && <span className="text-sm text-red-600">Не удалось добавить</span>

  if (quizId) {
    return (
      <div className="flex flex-col items-end gap-1">
        <Button
          type="button"
          size="sm"
          disabled={copy.isPending}
          onClick={() => {
            copy.mutate(quizId)
          }}
        >
          Добавить в тест
        </Button>
        {error}
      </div>
    )
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogTrigger render={<Button type="button" size="sm" />}>Добавить в тест</DialogTrigger>
        <DialogContent className="sm:max-w-md">
          <DialogHeader>
            <DialogTitle>В какой тест добавить?</DialogTitle>
          </DialogHeader>
          {quizzes.isPending && <p className="text-slate-500">Загрузка…</p>}
          {quizzes.data?.length === 0 && <p className="text-slate-500">Тестов пока нет</p>}
          <ul className="flex flex-col gap-2">
            {quizzes.data?.map((quiz) => (
              <li key={quiz.id}>
                <Button
                  type="button"
                  variant="outline"
                  className="w-full justify-start"
                  disabled={copy.isPending}
                  onClick={() => {
                    copy.mutate(quiz.id)
                  }}
                >
                  {quiz.title}
                </Button>
              </li>
            ))}
          </ul>
        </DialogContent>
      </Dialog>
      {error}
    </div>
  )
}
