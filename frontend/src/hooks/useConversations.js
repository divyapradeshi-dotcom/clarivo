import { useCallback, useEffect, useState } from 'react'

const STORAGE_KEY = 'clarivo.conversations.v1'

function sanitizeList(list) {
  if (!Array.isArray(list)) return []
  const seen = new Set()
  const clean = []
  for (const item of list) {
    if (!item || typeof item.id !== 'string' || seen.has(item.id)) continue
    seen.add(item.id)
    const now = new Date().toISOString()
    const createdAt = typeof item.createdAt === 'string' && item.createdAt ? item.createdAt : now
    clean.push({
      id: item.id,
      title:
        typeof item.title === 'string' && item.title.trim() ? item.title.trim() : 'Untitled conversation',
      createdAt,
      updatedAt:
        typeof item.updatedAt === 'string' && item.updatedAt ? item.updatedAt : createdAt,
    })
  }
  return clean
}

function readStoredConversations() {
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY)
    if (!raw) return []
    return sanitizeList(JSON.parse(raw))
  } catch {
    return []
  }
}

function sortByRecent(list) {
  return [...list].sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)))
}

/**
 * The backend has no "list conversations" endpoint yet, so the sidebar keeps a small
 * local registry (id + title + timestamps) in localStorage. History itself is always
 * loaded from GET /api/conversations/{id}.
 */
export function useConversations() {
  const [conversations, setConversations] = useState(readStoredConversations)

  useEffect(() => {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(conversations))
    } catch {
      // Storage may be unavailable (private mode / quota); the list then lives for this session only.
    }
  }, [conversations])

  const rememberConversation = useCallback((entry) => {
    if (!entry || typeof entry.id !== 'string' || !entry.id) return
    setConversations((prev) => {
      const now = new Date().toISOString()
      const existing = prev.find((conversation) => conversation.id === entry.id)
      const next = existing
        ? {
            ...existing,
            ...(entry.title ? { title: entry.title } : {}),
            ...(entry.updatedAt ? { updatedAt: entry.updatedAt } : {}),
          }
        : {
            id: entry.id,
            title: entry.title || 'Untitled conversation',
            createdAt: entry.createdAt || now,
            updatedAt: entry.updatedAt || now,
          }
      const rest = prev.filter((conversation) => conversation.id !== entry.id)
      return sortByRecent([next, ...rest])
    })
  }, [])

  const touchConversation = useCallback((id) => {
    const now = new Date().toISOString()
    setConversations((prev) => {
      if (!prev.some((conversation) => conversation.id === id)) return prev
      return sortByRecent(
        prev.map((conversation) =>
          conversation.id === id ? { ...conversation, updatedAt: now } : conversation,
        ),
      )
    })
  }, [])

  return { conversations, rememberConversation, touchConversation }
}
