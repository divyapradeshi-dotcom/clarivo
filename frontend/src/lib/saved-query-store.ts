export type SavedQueryTag = 'Revenue' | 'Growth' | 'Retention' | 'Operations'

export interface SavedQuery {
  id: string
  title: string
  question: string
  database: string
  tag: SavedQueryTag
  sql: string
  pinned: boolean
  lastRun: string
  createdAt: string
  updatedAt: string
}

const STORAGE_KEY_PREFIX = 'clarivo.saved-queries.v1'

function storageKey(userId: string): string {
  return `${STORAGE_KEY_PREFIX}.${userId}`
}

function getStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

export function createSavedQueryId(): string {
  const cryptoApi =
    typeof globalThis !== 'undefined' ? globalThis.crypto : undefined
  if (cryptoApi && typeof cryptoApi.randomUUID === 'function') {
    return cryptoApi.randomUUID()
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`
}

export function listSavedQueries(userId: string | null | undefined): SavedQuery[] {
  if (!userId) return []
  const storage = getStorage()
  if (!storage) return []
  try {
    const parsed = JSON.parse(storage.getItem(storageKey(userId)) ?? '[]') as unknown
    if (!Array.isArray(parsed)) return []
    return parsed.filter((item): item is SavedQuery => {
      if (!item || typeof item !== 'object') return false
      const record = item as Record<string, unknown>
      return (
        typeof record.id === 'string' &&
        typeof record.title === 'string' &&
        typeof record.question === 'string' &&
        typeof record.database === 'string' &&
        typeof record.sql === 'string' &&
        typeof record.pinned === 'boolean'
      )
    })
  } catch {
    return []
  }
}

export function saveSavedQueries(
  userId: string | null | undefined,
  queries: SavedQuery[],
): void {
  if (!userId) return
  const storage = getStorage()
  if (!storage) return
  try {
    storage.setItem(storageKey(userId), JSON.stringify(queries))
  } catch {
    // Storage may be unavailable; the current page state still works.
  }
}
