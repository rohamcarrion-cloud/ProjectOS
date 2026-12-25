import type { FocusItem, Tag, TodayPayload } from './types'

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') {
      return body.detail
    }
  } catch {
    // Fall through to the status text when the body is not JSON.
  }
  return response.statusText || 'Request failed'
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  })
  if (!response.ok) {
    throw new Error(await readError(response))
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export function fetchToday(date: string): Promise<TodayPayload> {
  return request<TodayPayload>(`/api/today?date=${encodeURIComponent(date)}`)
}

export function fetchTags(): Promise<Tag[]> {
  return request<Tag[]>('/api/tags')
}

export function createFocusItem(
  date: string,
  title: string,
  tags: string[],
): Promise<FocusItem> {
  return request<FocusItem>('/api/today/items', {
    method: 'POST',
    body: JSON.stringify({ date, title, tags }),
  })
}

export function updateFocusItem(
  id: number,
  patch: { title?: string; completed?: boolean; tags?: string[] },
): Promise<FocusItem> {
  return request<FocusItem>(`/api/today/items/${id}`, {
    method: 'PATCH',
    body: JSON.stringify(patch),
  })
}

export function deleteFocusItem(id: number): Promise<void> {
  return request<void>(`/api/today/items/${id}`, { method: 'DELETE' })
}

export function addTagToItem(id: number, name: string): Promise<FocusItem> {
  return request<FocusItem>(`/api/today/items/${id}/tags`, {
    method: 'POST',
    body: JSON.stringify({ name }),
  })
}

export function removeTagFromItem(id: number, tagId: number): Promise<FocusItem> {
  return request<FocusItem>(`/api/today/items/${id}/tags/${tagId}`, {
    method: 'DELETE',
  })
}
