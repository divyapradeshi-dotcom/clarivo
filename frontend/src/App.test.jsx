import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import App from './App'

function jsonResponse(body, { status = 200 } = {}) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
    text: async () => JSON.stringify(body),
  }
}

const clarificationResponse = {
  type: 'clarification',
  conversation_id: 'conv-1',
  assistant_response: 'Please clarify the following before I proceed:',
  state: 'NEEDS_CLARIFICATION',
  pending_clarification: [
    {
      id: 'q-metric',
      question: 'Which metric should be used?',
      options: ['Revenue', 'Order count'],
      allow_custom_input: true,
    },
  ],
  request_id: 'req-1',
}

const resultResponse = {
  type: 'result',
  conversation_id: 'conv-1',
  assistant_response: 'Revenue was 100.',
  state: 'COMPLETED',
  summary: 'Revenue was 100.',
  assumptions: ['Last month means the previous calendar month.'],
  sql: 'SELECT SUM(payment_value) AS revenue FROM order_payments',
  result: {
    columns: [{ name: 'revenue', data_type: 'numeric' }],
    rows: [{ revenue: 100 }],
    row_count: 1,
    truncated: false,
  },
  request_id: 'req-2',
}

describe('App flow (mocked backend)', () => {
  beforeEach(() => {
    window.localStorage.clear()
    vi.stubGlobal('fetch', vi.fn())
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.restoreAllMocks()
  })

  it('creates a conversation on first message, resolves a clarification, and clears on New conversation', async () => {
    const user = userEvent.setup()
    fetch.mockImplementation(async (url, options = {}) => {
      if (url === 'http://localhost:8000/api/conversations' && options.method === 'POST') {
        return jsonResponse(
          {
            conversation_id: 'conv-1',
            title: 'show me the sales performance',
            state: 'NEW',
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
          },
          { status: 201 },
        )
      }
      if (url.endsWith('/api/conversations/conv-1/messages') && options.method === 'POST') {
        return jsonResponse(clarificationResponse)
      }
      if (url.endsWith('/clarifications/resolve') && options.method === 'POST') {
        return jsonResponse(resultResponse)
      }
      throw new Error(`Unexpected fetch: ${options.method} ${url}`)
    })

    render(<App />)

    const input = screen.getByLabelText('Message Clarivo')
    await user.type(input, 'show me the sales performance')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    const log = screen.getByRole('log', { name: 'Conversation' })
    const revenueOption = await within(log).findByRole('button', { name: 'Revenue' })
    expect(within(log).getByText(/Please clarify the following/)).toBeInTheDocument()
    expect(within(log).getByText('show me the sales performance')).toBeInTheDocument()

    // First two calls: create conversation, then send the first message.
    expect(fetch).toHaveBeenCalledTimes(2)
    const createBody = JSON.parse(fetch.mock.calls[0][1].body)
    expect(createBody).toEqual({ title: 'show me the sales performance' })
    const firstMessageBody = JSON.parse(fetch.mock.calls[1][1].body)
    expect(firstMessageBody.message).toBe('show me the sales performance')
    expect(firstMessageBody.request_id).toMatch(/^[0-9a-f-]{36}$/)

    await user.click(revenueOption)

    expect(await within(log).findByText('Revenue was 100.')).toBeInTheDocument()
    expect(within(log).getAllByText('Revenue').length).toBeGreaterThan(0)
    expect(
      within(log).getByText('Last month means the previous calendar month.'),
    ).toBeInTheDocument()
    expect(within(log).getByRole('button', { name: 'Show generated SQL' })).toBeInTheDocument()
    expect(within(log).getByRole('button', { name: /Revenue/ })).toBeDisabled()

    // Clarification resolution call: same conversation, all answers together.
    expect(fetch).toHaveBeenCalledTimes(3)
    const [resolveUrl, resolveOptions] = fetch.mock.calls[2]
    expect(resolveUrl).toBe(
      'http://localhost:8000/api/conversations/conv-1/clarifications/resolve',
    )
    const resolveBody = JSON.parse(resolveOptions.body)
    expect(resolveBody.answers).toEqual([
      { question_id: 'q-metric', selected_option: 'Revenue' },
    ])
    expect(resolveBody.request_id).toMatch(/^[0-9a-f-]{36}$/)

    // Sidebar now lists the conversation; New conversation clears the chat.
    expect(screen.getByRole('button', { name: /show me the sales performance/ })).toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: 'New conversation' }))
    expect(within(log).queryByText('Revenue was 100.')).not.toBeInTheDocument()
    expect(within(log).queryByText('show me the sales performance')).not.toBeInTheDocument()
    expect(within(log).getByText('Ask your data in plain English')).toBeInTheDocument()
    // The sidebar registry still keeps the previous conversation for reload.
    expect(screen.getByRole('button', { name: /show me the sales performance/ })).toBeInTheDocument()
  })

  it('shows a friendly error with retry when the backend is unreachable', async () => {
    const user = userEvent.setup()
    fetch.mockRejectedValueOnce(new TypeError('Failed to fetch'))

    render(<App />)

    await user.type(screen.getByLabelText('Message Clarivo'), 'total revenue last month')
    await user.click(screen.getByRole('button', { name: 'Send' }))

    const log = screen.getByRole('log', { name: 'Conversation' })
    const alert = await screen.findByRole('alert')
    expect(alert).toHaveTextContent(/Cannot reach the Clarivo server/)
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
    expect(within(log).getByText('total revenue last month')).toBeInTheDocument()

    // Backend is back: retry resumes without duplicating the user's message.
    fetch.mockImplementation(async (url, options = {}) => {
      if (url === 'http://localhost:8000/api/conversations' && options.method === 'POST') {
        return jsonResponse(
          {
            conversation_id: 'conv-2',
            title: 'total revenue last month',
            state: 'NEW',
            created_at: '2026-01-01T00:00:00Z',
            updated_at: '2026-01-01T00:00:00Z',
          },
          { status: 201 },
        )
      }
      if (url.endsWith('/api/conversations/conv-2/messages') && options.method === 'POST') {
        return jsonResponse({ ...resultResponse, conversation_id: 'conv-2' })
      }
      throw new Error(`Unexpected fetch: ${options.method} ${url}`)
    })

    await user.click(screen.getByRole('button', { name: 'Try again' }))

    expect(await within(log).findByText('Revenue was 100.')).toBeInTheDocument()
    await waitFor(() => {
      expect(screen.queryByRole('alert')).not.toBeInTheDocument()
    })
    expect(within(log).getAllByText('total revenue last month')).toHaveLength(1)
  })
})
