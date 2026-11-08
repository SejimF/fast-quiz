import { useQuery } from '@tanstack/react-query'
import { useId, useState } from 'react'

import { searchCategories, slugify } from '@/api/catalog'
import { Input } from '@/components/ui/input'

/** Selected category: an existing one (id) or a new one to create on save (name only). */
export type CategoryValue = { id: string; name: string } | { id?: undefined; name: string }

interface CategoryComboboxProps {
  value: CategoryValue | null
  onChange: (value: CategoryValue | null) => void
  error?: string
}

export function CategoryCombobox({ value, onChange, error }: CategoryComboboxProps) {
  const id = useId()
  const [query, setQuery] = useState(value?.name ?? '')
  const [open, setOpen] = useState(false)
  const trimmed = query.trim()

  const { data: suggestions = [] } = useQuery({
    queryKey: ['categories', 'search', trimmed],
    queryFn: () => searchCategories(trimmed),
    enabled: open && trimmed.length > 0,
  })
  const exactMatch = suggestions.some((c) => c.slug === slugify(trimmed))

  function select(next: CategoryValue) {
    onChange(next)
    setQuery(next.name)
    setOpen(false)
  }

  return (
    <div className="relative flex flex-col gap-1">
      <label htmlFor={id} className="text-sm font-medium">
        Категория
      </label>
      <Input
        id={id}
        role="combobox"
        aria-expanded={open}
        aria-controls={`${id}-list`}
        aria-autocomplete="list"
        aria-invalid={error ? true : undefined}
        autoComplete="off"
        value={query}
        placeholder="Без категории"
        onChange={(event) => {
          setQuery(event.target.value)
          setOpen(true)
          if (value) onChange(null)
        }}
        onBlur={() => {
          setTimeout(() => {
            setOpen(false)
          }, 150)
        }}
      />
      {open && trimmed && (
        <ul
          id={`${id}-list`}
          role="listbox"
          aria-label="Категории"
          className="absolute top-full z-10 mt-1 w-full rounded-md border bg-white shadow"
        >
          {suggestions.map((category) => (
            <li
              key={category.id}
              role="option"
              aria-selected={value?.id === category.id}
              className="cursor-pointer px-3 py-2 hover:bg-slate-100"
              onMouseDown={(event) => {
                event.preventDefault()
              }}
              onClick={() => {
                select({ id: category.id, name: category.name })
              }}
            >
              {category.name}
            </li>
          ))}
          {!exactMatch && (
            <li
              role="option"
              aria-selected={false}
              className="cursor-pointer px-3 py-2 text-slate-600 hover:bg-slate-100"
              onMouseDown={(event) => {
                event.preventDefault()
              }}
              onClick={() => {
                select({ name: trimmed })
              }}
            >
              {`Создать «${trimmed}»`}
            </li>
          )}
        </ul>
      )}
      {error && <p className="text-sm text-red-600">{error}</p>}
    </div>
  )
}
