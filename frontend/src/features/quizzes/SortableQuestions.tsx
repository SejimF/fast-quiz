import {
  closestCenter,
  DndContext,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
  type DragEndEvent,
} from '@dnd-kit/core'
import {
  arrayMove,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from '@dnd-kit/sortable'
import { CSS } from '@dnd-kit/utilities'
import { GripVertical, X } from 'lucide-react'

import type { Question } from '@/api/questions'
import { Button } from '@/components/ui/button'

import { TYPE_LABELS } from '../questions/labels'

interface Props {
  questions: Question[]
  onReorder: (ids: string[]) => void
  onRemove: (id: string) => void
}

export function SortableQuestions({ questions, onReorder, onRemove }: Props) {
  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  )
  const ids = questions.map((question) => question.id)

  function handleDragEnd({ active, over }: DragEndEvent) {
    if (!over || active.id === over.id) return
    const from = ids.indexOf(String(active.id))
    const to = ids.indexOf(String(over.id))
    onReorder(arrayMove(ids, from, to))
  }

  return (
    <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
      <SortableContext items={ids} strategy={verticalListSortingStrategy}>
        <ol aria-label="Вопросы теста" className="flex flex-col gap-2">
          {questions.map((question, index) => (
            <SortableRow key={question.id} question={question} index={index} onRemove={onRemove} />
          ))}
        </ol>
      </SortableContext>
    </DndContext>
  )
}

interface RowProps {
  question: Question
  index: number
  onRemove: (id: string) => void
}

function SortableRow({ question, index, onRemove }: RowProps) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: question.id,
  })

  return (
    <li
      ref={setNodeRef}
      style={{ transform: CSS.Transform.toString(transform), transition }}
      className={`flex items-center gap-3 rounded-md border border-slate-200 bg-white p-3 ${
        isDragging ? 'shadow-lg' : ''
      }`}
    >
      <button
        type="button"
        className="cursor-grab text-slate-400 hover:text-slate-700"
        {...attributes}
        {...listeners}
        aria-label={`Переместить «${question.text}»`}
      >
        <GripVertical className="size-4" />
      </button>
      <span className="w-6 text-sm text-slate-500">{index + 1}.</span>
      <span data-testid="question-text" className="flex-1 truncate">
        {question.text}
      </span>
      <span className="text-sm text-slate-500">{TYPE_LABELS[question.type]}</span>
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        aria-label={`Убрать «${question.text}»`}
        onClick={() => {
          onRemove(question.id)
        }}
      >
        <X />
      </Button>
    </li>
  )
}
