import { getApiAuthToken, handleApiUnauthorized } from '@/lib/api-auth'

const DEFAULT_BASE_URL = 'http://localhost:8000'
const FRIENDLY_FALLBACK = 'I could not find that in your data. Try rephrasing.'

export interface AskHistoryTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface AskClarificationQuestion {
  id: string
  label: string
  options: string[]
  multiple: boolean
}

export interface AskRequest {
  question: string
  conversationId: string
  clarificationAnswers?: Record<string, string>
  history?: AskHistoryTurn[]
}

export interface AskChart {
  type: 'bar' | 'line'
  x: string
  y: string
}

export interface AskResponse {
  type?: 'answer' | 'clarification'
  answer: string
  message?: string
  sql: string
  columns: string[]
  rows: unknown[][]
  rowCount: number
  durationMs: number
  verified: boolean
  chart: AskChart | null
  questions?: AskClarificationQuestion[]
  error: string | null
}

export interface AskQuestionOptions {
  signal?: AbortSignal
  clarificationAnswers?: Record<string, string>
  history?: AskHistoryTurn[]
}

export class AskApiError extends Error {
  readonly status: number | null

  constructor(message: string, status: number | null = null) {
    super(message)
    this.name = 'AskApiError'
    this.status = status
  }
}

export function getApiBaseUrl(): string {
  const configured = import.meta.env?.VITE_API_BASE_URL
  const base = (typeof configured === 'string' && configured.trim()) || DEFAULT_BASE_URL
  return base.replace(/\/+$/, '')
}

function isSafeDetail(value: unknown): value is string {
  if (typeof value !== 'string') return false
  const trimmed = value.trim()
  if (!trimmed || trimmed.length > 300) return false
  return !/traceback|stack trace|exception|sqlalchemy|psycopg|syntax error at or near|\n\s+at\s/i.test(
    trimmed,
  )
}

function friendlyMessageForStatus(status: number, detail: unknown): string {
  if (status === 401) return 'Your session is not recognized. Please sign in again.'
  if (status === 403) {
    return isSafeDetail(detail)
      ? detail
      : 'You do not have permission to use Ask AI.'
  }
  if (status === 429) {
    return 'Too many questions right now. Please wait a moment and try again.'
  }
  if (status === 504) {
    return 'The question took too long to answer. Please try rephrasing it or ask something simpler.'
  }
  if (status >= 500 && status !== 504) {
    return 'The assistant is temporarily unavailable. Please try again in a moment.'
  }
  if (status === 422) {
    return isSafeDetail(detail) ? detail : FRIENDLY_FALLBACK
  }
  if (isSafeDetail(detail)) return detail
  return FRIENDLY_FALLBACK
}

function isClarificationQuestion(value: unknown): value is AskClarificationQuestion {
  if (typeof value !== 'object' || value === null) return false
  const record = value as Record<string, unknown>
  return (
    typeof record.id === 'string' &&
    typeof record.label === 'string' &&
    Array.isArray(record.options) &&
    record.options.every((option) => typeof option === 'string') &&
    typeof record.multiple === 'boolean'
  )
}

function isAskResponse(value: unknown): value is AskResponse {
  if (typeof value !== 'object' || value === null) return false
  const record = value as Record<string, unknown>
  if (
    record.type !== undefined &&
    record.type !== 'answer' &&
    record.type !== 'clarification'
  ) {
    return false
  }
  if (record.message !== undefined && typeof record.message !== 'string') return false
  if (
    record.questions !== undefined &&
    (!Array.isArray(record.questions) ||
      !record.questions.every(isClarificationQuestion))
  ) {
    return false
  }
  return (
    typeof record.answer === 'string' &&
    typeof record.sql === 'string' &&
    Array.isArray(record.columns) &&
    record.columns.every((column) => typeof column === 'string') &&
    Array.isArray(record.rows) &&
    record.rows.every((row) => Array.isArray(row)) &&
    typeof record.rowCount === 'number' &&
    typeof record.durationMs === 'number' &&
    typeof record.verified === 'boolean' &&
    (record.chart === null || (typeof record.chart === 'object' && record.chart !== null)) &&
    (record.error === null || typeof record.error === 'string')
  )
}

export async function askQuestion(
  question: string,
  conversationId: string,
  { signal, clarificationAnswers, history }: AskQuestionOptions = {},
): Promise<AskResponse> {
  const body: AskRequest = { question, conversationId }
  if (clarificationAnswers && Object.keys(clarificationAnswers).length > 0) {
    body.clarificationAnswers = clarificationAnswers
  }
  if (history && history.length > 0) {
    body.history = history
  }
  let response: Response

  try {
    const token = await getApiAuthToken()
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      Accept: 'application/json',
    }
    if (token) {
      headers.Authorization = `Bearer ${token}`
    }

    response = await fetch(`${getApiBaseUrl()}/api/ask`, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new AskApiError('Could not reach the assistant. Check your connection and try again.')
  }

  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    const detail =
      typeof payload === 'object' && payload !== null && 'detail' in payload
        ? (payload as { detail?: unknown }).detail
        : null
    if (response.status === 401) {
      handleApiUnauthorized()
    }
    throw new AskApiError(friendlyMessageForStatus(response.status, detail), response.status)
  }

  if (!isAskResponse(payload)) {
    throw new AskApiError('The assistant returned an unexpected response. Please try again.')
  }

  if (payload.error) {
    throw new AskApiError(
      isSafeDetail(payload.error) ? payload.error : FRIENDLY_FALLBACK,
      response.status,
    )
  }

  return payload
}
