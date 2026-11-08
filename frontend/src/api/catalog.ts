import { apiFetch } from './client'
import type { Category } from './questions'

export interface Tag {
  id: string
  name: string
}

export function listCategories(): Promise<Category[]> {
  return apiFetch<Category[]>('/categories')
}

export function searchCategories(query: string): Promise<Category[]> {
  return apiFetch<Category[]>(`/categories?${new URLSearchParams({ q: query }).toString()}`)
}

export function searchTags(query: string): Promise<Tag[]> {
  return apiFetch<Tag[]>(`/tags?${new URLSearchParams({ q: query }).toString()}`)
}

/** Same rules as the backend slug: lower, trim, collapsed spaces, ё→е. */
export function slugify(name: string): string {
  return name.toLowerCase().replaceAll('ё', 'е').trim().split(/\s+/).join(' ')
}
