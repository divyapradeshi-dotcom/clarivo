import type { AskResponse } from '@/lib/api'

const STORAGE_KEY_PREFIX = 'clarivo.ask.chats.v1'
const MAX_SAVED_CHATS = 50
const MAX_TITLE_LENGTH = 80

export type ChatFeedbackValue = 'up' | 'down'

export interface ChatClarificationState {
  answers: Record<string, string>
  resolved: boolean
  skipped?: boolean
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  response?: AskResponse
  clarification?: ChatClarificationState
  error?: string | null
  feedback?: ChatFeedbackValue | null
  createdAt: string
}

export interface SavedChat {
  id: string
  title: string
  createdAt: string
  updatedAt: string
  messages: ChatMessage[]
}

export function createId(prefix: string): string {
  const globalCrypto = typeof globalThis !== 'undefined' ? globalThis.crypto : undefined
  if (globalCrypto && typeof globalCrypto.randomUUID === 'function') {
    return `${prefix}_${globalCrypto.randomUUID()}`
  }
  return `${prefix}_${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 10)}`
}

export function makeChatTitle(question: string): string {
  const cleaned = question.replace(/\s+/g, ' ').trim()
  if (cleaned.length <= MAX_TITLE_LENGTH) return cleaned || 'New chat'
  return `${cleaned.slice(0, MAX_TITLE_LENGTH - 3).trimEnd()}...`
}

function getStorage(): Storage | null {
  try {
    if (typeof window === 'undefined' || !window.localStorage) return null
    return window.localStorage
  } catch {
    return null
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function isChatMessage(value: unknown): value is ChatMessage {
  if (!isRecord(value)) return false
  return (
    typeof value.id === 'string' &&
    (value.role === 'user' || value.role === 'assistant') &&
    typeof value.content === 'string' &&
    typeof value.createdAt === 'string'
  )
}

function isSavedChat(value: unknown): value is SavedChat {
  if (!isRecord(value)) return false
  return (
    typeof value.id === 'string' &&
    typeof value.title === 'string' &&
    typeof value.createdAt === 'string' &&
    typeof value.updatedAt === 'string' &&
    Array.isArray(value.messages) &&
    value.messages.every(isChatMessage)
  )
}

export function chatsStorageKey(userId: string): string {
  return `${STORAGE_KEY_PREFIX}.${userId}`
}

function readChats(userId: string | null | undefined): SavedChat[] {
  if (!userId) return []
  const storage = getStorage()
  if (!storage) return []
  try {
    const raw = storage.getItem(chatsStorageKey(userId))
    if (!raw) return []
    const parsed: unknown = JSON.parse(raw)
    if (!Array.isArray(parsed)) return []
    return parsed.filter(isSavedChat)
  } catch {
    return []
  }
}

function writeChats(userId: string | null | undefined, chats: SavedChat[]): void {
  if (!userId) return
  const storage = getStorage()
  if (!storage) return
  try {
    storage.setItem(
      chatsStorageKey(userId),
      JSON.stringify(chats.slice(0, MAX_SAVED_CHATS)),
    )
  } catch {
    // Storage may be full or unavailable; the in-memory chat still works.
  }
}

function sortByUpdatedAt(chats: SavedChat[]): SavedChat[] {
  return [...chats].sort((left, right) => right.updatedAt.localeCompare(left.updatedAt))
}

export function listChats(userId: string | null | undefined): SavedChat[] {
  return sortByUpdatedAt(readChats(userId))
}

export function getChat(chatId: string, userId: string | null | undefined): SavedChat | null {
  return readChats(userId).find((chat) => chat.id === chatId) ?? null
}

export function saveChat(chat: SavedChat, userId: string | null | undefined): void {
  if (!userId) return
  const chats = readChats(userId).filter((item) => item.id !== chat.id)
  chats.unshift(chat)
  writeChats(userId, sortByUpdatedAt(chats))
}

export function deleteChat(chatId: string, userId: string | null | undefined): void {
  writeChats(
    userId,
    readChats(userId).filter((chat) => chat.id !== chatId),
  )
}
