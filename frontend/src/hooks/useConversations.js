import { useCallback, useEffect, useMemo, useState } from 'react'
import { useUser } from '@clerk/react'

const STORAGE_KEY_PREFIX = 'clarivo.conversations.v1'

function storageKeyFor(userId) {
  return `${STORAGE_KEY_PREFIX}.${userId}`
}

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

function readStoredConversations(userId) {
  if (!userId) return []
  try {
    const raw = window.localStorage.getItem(storageKeyFor(userId))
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
 * per-user local registry (id + title + timestamps) in localStorage. History itself is
 * always loaded from GET /api/conversations/{id}.
 */
export function useConversations() {
  const { user } = useUser()
  const userId = user?.id ?? null
  const userKey = userId ?? ''

  const [conversationsByUser, setConversationsByUser] = useState(() => ({
    [userKey]: readStoredConversations(userId),
  }))

  const conversations = useMemo(
    () => conversationsByUser[userKey] ?? readStoredConversations(userId),
    [conversationsByUser, userKey, userId],
  )

  useEffect(() => {
    if (!userId || !conversationsByUser[userKey]) return
    try {
      window.localStorage.setItem(
        storageKeyFor(userId),
        JSON.stringify(conversationsByUser[userKey]),
      )
    } catch {
      // Storage may be unavailable (private mode / quota); the list then lives for this session only.
    }
  }, [conversationsByUser, userKey, userId])

  const rememberConversation = useCallback(
    (entry) => {
      if (!entry || typeof entry.id !== 'string' || !entry.id) return
      setConversationsByUser((previous) => {
        const current = previous[userKey] ?? readStoredConversations(userId)
        const now = new Date().toISOString()
        const existing = current.find((conversation) => conversation.id === entry.id)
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
        const rest = current.filter((conversation) => conversation.id !== entry.id)
        return {
          ...previous,
          [userKey]: sortByRecent([next, ...rest]),
        }
      })
    },
    [userKey, userId],
  )

  const touchConversation = useCallback(
    (id) => {
      const now = new Date().toISOString()
      setConversationsByUser((previous) => {
        const current = previous[userKey] ?? readStoredConversations(userId)
        if (!current.some((conversation) => conversation.id === id)) {
          return previous
        }
        return {
          ...previous,
          [userKey]: sortByRecent(
            current.map((conversation) =>
              conversation.id === id ? { ...conversation, updatedAt: now } : conversation,
            ),
          ),
        }
      })
    },
    [userKey, userId],
  )

  return { conversations, rememberConversation, touchConversation }
}
