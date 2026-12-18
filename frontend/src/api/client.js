import { getApiAuthToken, handleApiUnauthorized } from '../lib/api-auth'

const DEFAULT_BASE_URL = 'http://localhost:8000'
const REQUEST_TIMEOUT_MS = 120000

/**
 * Error type raised for every failed API call. `message` is always safe to show to the user;
 * raw backend details are intentionally never attached.
 */
export class ApiError extends Error {
  constructor(message, { kind = 'http', status = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.kind = kind
    this.status = status
  }
}

export function getApiBaseUrl() {
  const configured = import.meta.env?.VITE_API_BASE_URL
  const base = (typeof configured === 'string' && configured.trim()) || DEFAULT_BASE_URL
  return base.replace(/\/+$/, '')
}

function messageForStatus(status) {
  if (status === 401) {
    return 'Your session is not recognized. Please sign in again.'
  }
  if (status === 403) {
    return 'You do not have permission to perform this action.'
  }
  if (status === 404) {
    return 'This conversation could not be found. It may have been removed from the server.'
  }
  if (status === 409) {
    return 'A previous request is still being processed. Please wait a moment and try again.'
  }
  if (status === 422) {
    return 'That request could not be accepted. Please rephrase your message and try again.'
  }
  if (status === 429) {
    return 'The service is busy right now. Please wait a moment and try again.'
  }
  if (status >= 500) {
    return 'The Clarivo service is temporarily unavailable. Please try again in a moment.'
  }
  return 'Something went wrong while sending your request. Please try again.'
}

async function request(path, { method = 'GET', body } = {}) {
  const controller = new AbortController()
  const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS)

  let response
  try {
    const headers = { Accept: 'application/json' }
    if (body !== undefined) headers['Content-Type'] = 'application/json'
    const token = await getApiAuthToken()
    if (token) headers.Authorization = `Bearer ${token}`

    response = await fetch(`${getApiBaseUrl()}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })
  } catch (error) {
    if (error?.name === 'AbortError') {
      throw new ApiError('The request took too long. Please try again.', { kind: 'timeout' })
    }
    throw new ApiError(
      'Cannot reach the Clarivo server. Make sure the backend is running, then try again.',
      { kind: 'network' },
    )
  } finally {
    clearTimeout(timeoutId)
  }

  if (!response.ok) {
    // Drain the body quietly so the connection can be reused; never surface raw internals.
    try {
      await response.text()
    } catch {
      // ignore
    }
    if (response.status === 401) {
      handleApiUnauthorized()
    }
    throw new ApiError(messageForStatus(response.status), {
      kind: 'http',
      status: response.status,
    })
  }

  if (response.status === 204) return null

  try {
    return await response.json()
  } catch {
    throw new ApiError('The server sent an unexpected response. Please try again.', {
      kind: 'parse',
    })
  }
}

export function createConversation({ title } = {}) {
  const body = {}
  if (title) body.title = title
  return request('/api/conversations', { method: 'POST', body })
}

export function sendMessage(conversationId, message, { requestId } = {}) {
  const body = { message }
  if (requestId) body.request_id = requestId
  return request(`/api/conversations/${encodeURIComponent(conversationId)}/messages`, {
    method: 'POST',
    body,
  })
}

export function resolveClarifications(conversationId, answers, { requestId } = {}) {
  const body = { answers }
  if (requestId) body.request_id = requestId
  return request(
    `/api/conversations/${encodeURIComponent(conversationId)}/clarifications/resolve`,
    { method: 'POST', body },
  )
}

export function getConversationHistory(conversationId) {
  return request(`/api/conversations/${encodeURIComponent(conversationId)}`)
}
