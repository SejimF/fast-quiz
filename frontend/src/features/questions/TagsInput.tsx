import { useQuery } from '@tanstack/react-query'
import { X } from 'lucide-react'
import { useId, useState } from 'react'

import { searchTags } from '@/api/catalog'
import { Badge } from '@/components/ui/badge'
import { Input } from '@/components/ui/input'

const MAX_TAG_LENGTH = 32

interface TagsInputProps {
  value: string[]
  onChange: (tags: string[]) => void
  error?: string
}

export function TagsInput({ value, onChange, error }: TagsInputProps) {
  const id = useId()
  const [query, setQuery] = useState('')
  const trimmed = query.trim().toLowerCase()

  const { data: suggestions = [] } = useQuery({
    queryKey: ['tags', 'search', trimmed],
    queryFn: () => searchTags(trimmed),
    enabled: trimmed.length > 0,
  })
  const visible = suggestions.filter((tag) => !value.includes(tag.name))

  function add(raw: string) {
    const tag = raw.trim().toLowerCase()
    if (tag && tag.length <= MAX_TAG_LENGTH && !value.includes(tag)) onChange([...value, tag])
    setQuery('')
  }

  return (
    <div className="relative flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium">
        Тэги
      </label>
      {value.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {value.map((tag) => (
            <Badge key={tag} variant="secondary" className="gap-1">
              {tag}
              <button
                type="button"
                aria-label={`Удалить тэг ${tag}`}
                onClick={() => {
                  onChange(value.filter((t) => t !== tag))
                }}
              >
                <X className="size-3" />
              </button>
            </Badge>
          ))}
        </div>
      )}
      <Input
        id={id}
        role="combobox"
        aria-expanded={visible.length > 0}
        aria-controls={`${id}-list`}
        aria-invalid={error ? true : undefined}
        autoComplete="off"
        maxLength={MAX_TAG_LENGTH}
        value={query}
        placeholder="Введите тэг и нажмите Enter"
        onChange={(event) => {
          setQuery(event.target.value)
        }}
        onKeyDown={(event) => {
          if (event.key === 'Enter') {
            event.preventDefault()
            add(query)
          }
        }}
      />
      {trimmed && visible.length > 0 && (
        <ul
          id={`${id}-list`}
          role="listbox"
          aria-label="Подсказки тэгов"
          className="absolute top-full z-10 mt-1 w-full rounded-md border bg-white shadow"
        >
          {visible.map((tag) => (
            <li
              key={tag.id}
              role="option"
              aria-selected={false}
              className="cursor-pointer px-3 py-2 hover:bg-slate-100"
              onClick={() => {
                add(tag.name)
              }}
            >
              {tag.name}
            </li>
          ))}
        </ul>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}
    </div>
  )
}
