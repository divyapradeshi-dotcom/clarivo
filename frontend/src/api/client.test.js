import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  createConversation,
  getApiBaseUrl,
  getConversationHistory,
  resolveClarifications,
  sendMessage,
} from './client'
import { configureApiAuth } from '../lib/api-auth'

function jsonResponse(body, { status = 200 } = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
  }
}

describe('API client', () => {
  beforeEach(() => {
    configureApiAuth({ getToken: null, onUnauthorized: null })
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    configureApiAuth({ getToken: null, onUnauthorized: null })
    vi.unstubAllGlobals()
    vi.unstubAllEnvs()
    vi.restoreAllMocks()
  })

  it('defaults the base URL and strips trailing slashes from VITE_API_BASE_URL', () => {
    expect(getApiBaseUrl()).toBe('http://localhost:8000')
    vi.stubEnv('VITE_API_BASE_URL', 'http://127.0.0.1:9000/api-proxy/')
    expect(getApiBaseUrl()).toBe('http://127.0.0.1:9000/api-proxy')
  })

  it('creates a conversation with POST /api/conversations', async () => {
    fetch.mockResolvedValue(
      jsonResponse({ conversation_id: 'conv-1', state: 'NEW', title: 'Revenue' }, { status: 201 }),
    )

    const result = await createConversation({ title: 'Revenue' })

    expect(result.conversation_id).toBe('conv-1')
    expect(fetch).toHaveBeenCalledTimes(1)
    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/conversations')
    expect(options.method).toBe('POST')
    expect(options.headers['Content-Type']).toBe('application/json')
    expect(JSON.parse(options.body)).toEqual({ title: 'Revenue' })
  })

  it('sends a message to the conversation messages endpoint with request_id', async () => {
    fetch.mockResolvedValue(jsonResponse({ type: 'result', assistant_response: 'ok' }))

    await sendMessage('conv-1', 'total revenue', { requestId: 'req-1' })

    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/conversations/conv-1/messages')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ message: 'total revenue', request_id: 'req-1' })
  })

  it('sends all clarification answers to the resolve endpoint', async () => {
    fetch.mockResolvedValue(jsonResponse({ type: 'result', assistant_response: 'done' }))

    const answers = [
      { question_id: 'q1', selected_option: 'Revenue' },
      { question_id: 'q2', custom_input: 'last month' },
    ]
    await resolveClarifications('conv-1', answers, { requestId: 'req-2' })

    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/conversations/conv-1/clarifications/resolve')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ answers, request_id: 'req-2' })
  })

  it('loads conversation history with GET', async () => {
    fetch.mockResolvedValue(jsonResponse({ conversation_id: 'conv-1', messages: [] }))

    const history = await getConversationHistory('conv-1')

    expect(history.conversation_id).toBe('conv-1')
    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/conversations/conv-1')
    expect(options.method).toBe('GET')
    expect(options.body).toBeUndefined()
  })

  it('turns a network failure into a friendly ApiError', async () => {
    fetch.mockRejectedValue(new TypeError('Failed to fetch'))

    const error = await getConversationHistory('conv-1').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.kind).toBe('network')
    expect(error.message).toMatch(/Cannot reach the Clarivo server/)
  })

  it('never exposes raw backend internals on HTTP errors', async () => {
    fetch.mockResolvedValue(
      jsonResponse(
        { detail: 'Traceback: password=secret api_key=abc123 internal stack' },
        { status: 500 },
      ),
    )

    const error = await sendMessage('conv-1', 'hello').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.kind).toBe('http')
    expect(error.status).toBe(500)
    expect(error.message).toMatch(/temporarily unavailable/)
    expect(error.message).not.toMatch(/Traceback|password|api_key|secret/i)
  })

  it('maps 404 to a not-found message', async () => {
    fetch.mockResolvedValue(jsonResponse({ detail: 'Conversation not found' }, { status: 404 }))

    const error = await getConversationHistory('missing').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(404)
    expect(error.message).toMatch(/could not be found/)
    expect(error.message).not.toContain('Conversation not found')
  })

  it('adds the verified Clerk bearer token to every request', async () => {
    configureApiAuth({ getToken: async () => 'clerk-session-token' })
    fetch.mockResolvedValue(jsonResponse({ conversation_id: 'conv-1', messages: [] }))

    await getConversationHistory('conv-1')

    const [, options] = fetch.mock.calls[0]
    expect(options.headers.Authorization).toBe('Bearer clerk-session-token')
    expect(options.headers).not.toHaveProperty('X-User-Id')
    expect(options.headers).not.toHaveProperty('X-User-Role')
  })

  it('signs the user out when the backend rejects the session with 401', async () => {
    const onUnauthorized = vi.fn()
    configureApiAuth({ getToken: async () => 'expired-token', onUnauthorized })
    fetch.mockResolvedValue(jsonResponse({ detail: 'Session invalid' }, { status: 401 }))

    const error = await getConversationHistory('conv-1').catch((caught) => caught)

    expect(error).toBeInstanceOf(ApiError)
    expect(error.status).toBe(401)
    expect(error.message).toMatch(/session is not recognized/)
    expect(onUnauthorized).toHaveBeenCalledTimes(1)
  })
})
