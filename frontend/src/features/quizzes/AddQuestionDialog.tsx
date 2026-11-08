import { useQuery } from '@tanstack/react-query'
import { useId, useState } from 'react'
import { Link } from 'react-router'

import { listMyQuestions } from '@/api/questions'
import { Button } from '@/components/ui/button'
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/dialog'
import { Input } from '@/components/ui/input'

interface Props {
  excludeIds: string[]
  onAdd: (id: string) => void
}

export function AddQuestionDialog({ excludeIds, onAdd }: Props) {
  const searchId = useId()
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const questions = useQuery({
    queryKey: ['questions', 'mine', { q: search }],
    queryFn: () => listMyQuestions({ q: search }),
    enabled: open,
  })
  const available = questions.data?.items.filter((q) => !excludeIds.includes(q.id)) ?? []

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger render={<Button type="button" />}>Добавить вопрос</DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Добавить вопрос</DialogTitle>
        </DialogHeader>
        <label htmlFor={searchId} className="text-sm">
          Поиск
        </label>
        <Input
          id={searchId}
          value={search}
          onChange={(event) => {
            setSearch(event.target.value)
          }}
        />
        {questions.isPending && <p className="text-slate-500">Загрузка…</p>}
        {questions.data && available.length === 0 && (
          <p className="text-slate-500">Подходящих вопросов нет</p>
        )}
        <ul className="flex max-h-80 flex-col gap-2 overflow-y-auto">
          {available.map((question) => (
            <li key={question.id} className="flex items-center gap-2">
              <span className="flex-1 truncate">{question.text}</span>
              <Button
                type="button"
                size="sm"
                variant="outline"
                aria-label={`Добавить «${question.text}»`}
                onClick={() => {
                  onAdd(question.id)
                  setOpen(false)
                }}
              >
                Добавить
              </Button>
            </li>
          ))}
        </ul>
        <Link to="/questions/new" className="text-sm underline">
          Создать новый
        </Link>
      </DialogContent>
    </Dialog>
  )
}
