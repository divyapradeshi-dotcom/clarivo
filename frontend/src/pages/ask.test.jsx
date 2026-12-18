import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import AppRouter from '@/router'
import { MOCK_AUTH_TOKEN, MOCK_USER_ID } from '@/test/clerk-mock'

const originalCreateObjectURL = URL.createObjectURL
const originalRevokeObjectURL = URL.revokeObjectURL

function renderApp(initialEntries = ['/ask']) {
  return render(
    <MemoryRouter initialEntries={initialEntries}>
      <AppRouter />
    </MemoryRouter>,
  )
}

function jsonResponse(body, { ok = true, status = 200 } = {}) {
  return Promise.resolve({
    ok,
    status,
    json: async () => body,
  })
}

const longRows = Array.from({ length: 12 }, (_, index) => [
  `Month ${index + 1}`,
  (index + 1) * 1000,
])

const revenueResponse = {
  answer: 'Revenue was highest in Month 12 at 12,000.',
  sql: 'SELECT month, revenue FROM monthly_revenue LIMIT 1000',
  columns: ['month', 'revenue'],
  rows: longRows,
  rowCount: 12,
  durationMs: 310,
  verified: true,
  chart: { type: 'bar', x: 'month', y: 'revenue' },
  error: null,
}

beforeEach(() => {
  window.localStorage.clear()
  URL.createObjectURL = vi.fn(() => 'blob:mock')
  URL.revokeObjectURL = vi.fn()
  Object.defineProperty(navigator, 'clipboard', {
    value: { writeText: vi.fn().mockResolvedValue(undefined) },
    configurable: true,
  })
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.restoreAllMocks()
  window.localStorage.clear()
  if (originalCreateObjectURL) {
    URL.createObjectURL = originalCreateObjectURL
  } else {
    delete URL.createObjectURL
  }
  if (originalRevokeObjectURL) {
    URL.revokeObjectURL = originalRevokeObjectURL
  } else {
    delete URL.revokeObjectURL
  }
})

describe('Ask AI page', () => {
  it('renders the empty state, suggestion chips, and full-height chat input', async () => {
    renderApp(['/ask'])

    expect(
      await screen.findByRole('heading', { name: 'Ask anything about your data' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Ask AI', level: 1 })).toBeInTheDocument()
    expect(
      within(screen.getByRole('navigation', { name: 'breadcrumb' })).getByText('Ask AI'),
    ).toBeInTheDocument()

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' })
    const navLinks = within(sidebar).getAllByRole('link')
    expect(navLinks[4]).toHaveTextContent('Ask AI')
    expect(within(sidebar).getByRole('link', { name: 'Ask AI' })).toHaveAttribute(
      'aria-current',
      'page',
    )

    for (const suggestion of [
      'Revenue last 30 days',
      'Top 5 customers',
      'Churn this month',
      'New users per week',
    ]) {
      expect(screen.getByRole('button', { name: suggestion })).toBeInTheDocument()
    }

    expect(screen.getByLabelText('Ask a question')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'New chat' })).toBeInTheDocument()
  })

  it('sends a suggested question, shows loading, and renders the grounded result card', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn()
    let resolveFetch
    fetchMock.mockReturnValueOnce(
      new Promise((resolve) => {
        resolveFetch = resolve
      }),
    )
    vi.stubGlobal('fetch', fetchMock)
    const anchorClick = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(() => {})

    renderApp(['/ask'])
    await screen.findByRole('heading', { name: 'Ask anything about your data' })

    await user.click(screen.getByRole('button', { name: 'Revenue last 30 days' }))

    expect(screen.getByText('Revenue last 30 days')).toBeInTheDocument()
    expect(await screen.findByText('Querying database...')).toBeInTheDocument()
    expect(screen.getByLabelText('Ask a question')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()

    expect(fetchMock).toHaveBeenCalledTimes(1)
    const [url, init] = fetchMock.mock.calls[0]
    expect(url).toBe('http://localhost:8000/api/ask')
    expect(init.method).toBe('POST')
    expect(init.headers).toMatchObject({
      'Content-Type': 'application/json',
      Authorization: `Bearer ${MOCK_AUTH_TOKEN}`,
    })
    expect(init.headers).not.toHaveProperty('X-User-Id')
    expect(init.headers).not.toHaveProperty('X-User-Role')
    const requestBody = JSON.parse(init.body)
    expect(requestBody.question).toBe('Revenue last 30 days')
    expect(typeof requestBody.conversationId).toBe('string')
    expect(requestBody.conversationId.length).toBeGreaterThan(0)

    await act(async () => {
      resolveFetch(await jsonResponse(revenueResponse))
    })

    expect(
      await screen.findByText('Revenue was highest in Month 12 at 12,000.'),
    ).toBeInTheDocument()
    expect(screen.queryByText('Querying database...')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Send' })).toBeDisabled()

    // Result table shows at most 10 rows until "Show all" is clicked.
    const table = screen.getByRole('table')
    expect(within(table).getAllByRole('row')).toHaveLength(11)
    expect(within(table).getByRole('columnheader', { name: 'Month' })).toBeInTheDocument()
    expect(within(table).getByRole('columnheader', { name: 'Revenue' })).toBeInTheDocument()
    expect(within(table).getByText('Month 1')).toBeInTheDocument()
    expect(within(table).queryByText('Month 11')).not.toBeInTheDocument()
    expect(within(table).getByText('$1,000.00')).toBeInTheDocument()
    expect(screen.getByText('Showing 10 of 12 rows')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Show all' }))
    expect(within(screen.getByRole('table')).getAllByRole('row')).toHaveLength(13)
    expect(within(screen.getByRole('table')).getByText('Month 11')).toBeInTheDocument()
    expect(within(screen.getByRole('table')).getByText('$12,000.00')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Show fewer' })).toBeInTheDocument()

    // Optional chart from the backend config.
    expect(screen.getByText('Revenue by Month')).toBeInTheDocument()

    // Collapsible SQL with copy button.
    expect(screen.queryByText(revenueResponse.sql)).not.toBeInTheDocument()
    await user.click(screen.getByRole('button', { name: /View SQL/ }))
    expect(screen.getByText(revenueResponse.sql)).toBeInTheDocument()
    const clipboardWrite = vi
      .spyOn(navigator.clipboard, 'writeText')
      .mockResolvedValue(undefined)
    await user.click(screen.getByRole('button', { name: 'Copy SQL' }))
    expect(clipboardWrite).toHaveBeenCalledWith(revenueResponse.sql)
    expect(screen.getByText('Copied')).toBeInTheDocument()

    // Footer badge, row count + query time, and feedback buttons.
    expect(screen.getByText('Verified from database')).toBeInTheDocument()
    expect(screen.getByText(/12 rows · 0\.3s/)).toBeInTheDocument()
    const thumbsUp = screen.getByRole('button', { name: 'Thumbs up' })
    const thumbsDown = screen.getByRole('button', { name: 'Thumbs down' })
    expect(thumbsUp).toHaveAttribute('aria-pressed', 'false')
    await user.click(thumbsUp)
    expect(thumbsUp).toHaveAttribute('aria-pressed', 'true')
    expect(thumbsDown).toHaveAttribute('aria-pressed', 'false')
    await user.click(thumbsDown)
    expect(thumbsDown).toHaveAttribute('aria-pressed', 'true')
    expect(thumbsUp).toHaveAttribute('aria-pressed', 'false')

    // CSV download uses all rows, not just the visible 10.
    await user.click(screen.getByRole('button', { name: /Download CSV/ }))
    expect(URL.createObjectURL).toHaveBeenCalledTimes(1)
    const blob = URL.createObjectURL.mock.calls[0][0]
    expect(blob).toBeInstanceOf(Blob)
    expect(blob.type).toContain('text/csv')
    expect(anchorClick).toHaveBeenCalledTimes(1)
    expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock')
  })

  it('sends on Enter, inserts a newline on Shift+Enter, and shows friendly errors only', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockReturnValueOnce({
        ok: false,
        status: 422,
        json: async () => ({
          detail: 'I could not find that in your data. Try rephrasing.',
        }),
      })
      .mockReturnValueOnce({
        ok: false,
        status: 500,
        json: async () => ({
          detail:
            'Traceback (most recent call last):\n  File "app.py", line 42, in ask\nInternalError: boom',
        }),
      })
      .mockReturnValueOnce({
        ok: false,
        status: 429,
        json: async () => ({ detail: 'Too many requests' }),
      })
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    const textarea = await screen.findByLabelText('Ask a question')

    await user.type(textarea, 'First line{shift>}{enter}{/shift}Second line')
    expect(textarea).toHaveValue('First line\nSecond line')
    expect(fetchMock).not.toHaveBeenCalled()

    await user.type(textarea, '{enter}')
    expect(
      await screen.findByText('I could not find that in your data. Try rephrasing.'),
    ).toBeInTheDocument()
    const alert = screen.getByRole('alert')
    expect(alert).toHaveTextContent('I could not find that in your data. Try rephrasing.')
    expect(alert).not.toHaveTextContent('Traceback')
    expect(screen.queryByText(/Traceback/)).not.toBeInTheDocument()

    const body = JSON.parse(fetchMock.mock.calls[0][1].body)
    expect(body.question).toBe('First line\nSecond line')
    expect(textarea).toHaveValue('')

    await user.type(textarea, 'Second question{enter}')
    expect(
      await screen.findByText('The assistant is temporarily unavailable. Please try again in a moment.'),
    ).toBeInTheDocument()
    expect(screen.queryByText(/Traceback/)).not.toBeInTheDocument()
    expect(screen.queryByText(/InternalError/)).not.toBeInTheDocument()

    await user.type(textarea, 'Third question{enter}')
    expect(
      await screen.findByText('Too many questions right now. Please wait a moment and try again.'),
    ).toBeInTheDocument()
    expect(fetchMock).toHaveBeenCalledTimes(3)
  })

  it('collects clarification answers, shows them as a user bubble, and keeps the card read-only', async () => {
    const user = userEvent.setup()
    const clarificationResponse = {
      type: 'clarification',
      answer: 'Happy to help! A few quick questions so I show the right data:',
      message: 'Happy to help! A few quick questions so I show the right data:',
      sql: '',
      columns: [],
      rows: [],
      rowCount: 0,
      durationMs: 0,
      verified: false,
      chart: null,
      questions: [
        {
          id: 'time_period',
          label: 'Which time period should be included?',
          options: ['Last 7 days', 'Last 30 days', 'Last 90 days'],
          multiple: false,
        },
        {
          id: 'metric',
          label: 'Which metric would you like to use?',
          options: ['Revenue', 'Order count'],
          multiple: false,
        },
      ],
      error: null,
    }
    const fetchMock = vi
      .fn()
      .mockReturnValueOnce(jsonResponse(clarificationResponse))
      .mockReturnValueOnce(jsonResponse({ ...revenueResponse, type: 'answer' }))
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    await user.type(await screen.findByLabelText('Ask a question'), 'How are we doing?{enter}')

    expect(
      await screen.findByText('Happy to help! A few quick questions so I show the right data:'),
    ).toBeInTheDocument()
    expect(
      screen.getByRole('group', { name: 'Which time period should be included?' }),
    ).toBeInTheDocument()
    const showResults = screen.getByRole('button', { name: 'Show results' })
    expect(showResults).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Last 30 days' }))
    expect(showResults).toBeDisabled()
    await user.click(screen.getByRole('button', { name: 'Revenue' }))
    expect(showResults).toBeEnabled()

    await user.click(showResults)
    expect(await screen.findByText(revenueResponse.answer)).toBeInTheDocument()

    expect(fetchMock).toHaveBeenCalledTimes(2)
    const firstBody = JSON.parse(fetchMock.mock.calls[0][1].body)
    const secondBody = JSON.parse(fetchMock.mock.calls[1][1].body)
    expect(secondBody.question).toBe('How are we doing?')
    expect(secondBody.conversationId).toBe(firstBody.conversationId)
    expect(secondBody.clarificationAnswers).toEqual({
      time_period: 'Last 30 days',
      metric: 'Revenue',
    })
    expect(secondBody.history).toEqual([{ role: 'user', content: 'How are we doing?' }])

    // Selected choices appear as a normal user bubble.
    expect(screen.getByText('Last 30 days · Revenue')).toBeInTheDocument()

    // Clarification card remains visible but read-only.
    expect(
      screen.getByText('Happy to help! A few quick questions so I show the right data:'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show results' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Last 30 days' })).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Revenue' })).not.toBeInTheDocument()
    expect(screen.queryByText('Skip, use defaults')).not.toBeInTheDocument()
  })

  it('skips clarification with defaults and sends the defaults sentinel', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockReturnValueOnce(
        jsonResponse({
          type: 'clarification',
          answer: 'Happy to help! A few quick questions so I show the right data:',
          message: 'Happy to help! A few quick questions so I show the right data:',
          sql: '',
          columns: [],
          rows: [],
          rowCount: 0,
          durationMs: 0,
          verified: false,
          chart: null,
          questions: [
            {
              id: 'metric',
              label: 'Which metric would you like to use?',
              options: ['Revenue', 'Order count'],
              multiple: false,
            },
          ],
          error: null,
        }),
      )
      .mockReturnValueOnce(
        jsonResponse({
          type: 'answer',
          answer: 'Showing last 30 days, overall revenue. Total revenue was 12,000.',
          sql: 'SELECT SUM(revenue) FROM monthly_revenue',
          columns: ['revenue'],
          rows: [[12000]],
          rowCount: 1,
          durationMs: 200,
          verified: true,
          chart: null,
          questions: [],
          error: null,
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    await user.type(await screen.findByLabelText('Ask a question'), 'Show me sales{enter}')
    await user.click(await screen.findByRole('button', { name: 'Skip, use defaults' }))

    expect(
      await screen.findByText('Showing last 30 days, overall revenue. Total revenue was 12,000.'),
    ).toBeInTheDocument()

    const secondBody = JSON.parse(fetchMock.mock.calls[1][1].body)
    expect(secondBody.clarificationAnswers).toEqual({ __defaults: 'true' })
    expect(
      screen.getByText('Use defaults (Last 30 days · Revenue · Overall)'),
    ).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show results' })).not.toBeInTheDocument()
  })

  it('accepts a free-text clarification answer', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockReturnValueOnce(
        jsonResponse({
          type: 'clarification',
          answer: 'Happy to help! A few quick questions so I show the right data:',
          message: 'Happy to help! A few quick questions so I show the right data:',
          sql: '',
          columns: [],
          rows: [],
          rowCount: 0,
          durationMs: 0,
          verified: false,
          chart: null,
          questions: [
            {
              id: 'metric',
              label: 'Which metric would you like to use?',
              options: ['Revenue', 'Order count'],
              multiple: false,
            },
          ],
          error: null,
        }),
      )
      .mockReturnValueOnce(jsonResponse(revenueResponse))
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    await user.type(await screen.findByLabelText('Ask a question'), 'How are we doing?{enter}')

    const freeText = await screen.findByLabelText('Answer for: Which metric would you like to use?')
    const showResults = screen.getByRole('button', { name: 'Show results' })
    expect(showResults).toBeDisabled()

    await user.type(freeText, 'average order value')
    expect(showResults).toBeEnabled()
    await user.click(showResults)

    expect(await screen.findByText(revenueResponse.answer)).toBeInTheDocument()
    const secondBody = JSON.parse(fetchMock.mock.calls[1][1].body)
    expect(secondBody.clarificationAnswers).toEqual({ metric: 'average order value' })
    expect(screen.getAllByText('average order value').length).toBeGreaterThanOrEqual(2)
  })

  it('handles clarification responses without a table or SQL block', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockReturnValue(
      jsonResponse({
        answer: 'Do you mean revenue or order count?',
        sql: '',
        columns: [],
        rows: [],
        rowCount: 0,
        durationMs: 12,
        verified: false,
        chart: null,
        error: null,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    await user.type(await screen.findByLabelText('Ask a question'), 'How are we doing?{enter}')

    expect(await screen.findByText('Do you mean revenue or order count?')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /View SQL/ })).not.toBeInTheDocument()
    expect(screen.queryByText('Verified from database')).not.toBeInTheDocument()
  })

  it('starts a new chat, saves history, lists past chats on /history, and reopens one', async () => {
    const user = userEvent.setup()
    const fetchMock = vi.fn().mockReturnValue(
      jsonResponse({
        answer: 'The top customer is Customer 42.',
        sql: 'SELECT customer_name, revenue FROM top_customers LIMIT 1000',
        columns: ['customer_name', 'revenue'],
        rows: [['Customer 42', 48200]],
        rowCount: 1,
        durationMs: 210,
        verified: true,
        chart: null,
        error: null,
      }),
    )
    vi.stubGlobal('fetch', fetchMock)

    renderApp(['/ask'])
    const textarea = await screen.findByLabelText('Ask a question')
    await user.type(textarea, 'Top 5 customers{enter}')
    expect(await screen.findByText('The top customer is Customer 42.')).toBeInTheDocument()
    expect(screen.getByText('1 row · 0.2s')).toBeInTheDocument()

    const stored = JSON.parse(
      window.localStorage.getItem(`clarivo.ask.chats.v1.${MOCK_USER_ID}`),
    )
    expect(stored).toHaveLength(1)
    expect(stored[0].title).toBe('Top 5 customers')
    expect(stored[0].messages).toHaveLength(2)

    await user.click(screen.getByRole('button', { name: 'New chat' }))
    expect(
      await screen.findByRole('heading', { name: 'Ask anything about your data' }),
    ).toBeInTheDocument()
    expect(screen.queryByText('The top customer is Customer 42.')).not.toBeInTheDocument()

    const sidebar = screen.getByRole('complementary', { name: 'Sidebar' })
    await user.click(within(sidebar).getByRole('link', { name: 'History' }))

    expect(
      await screen.findByRole('heading', { name: 'Past AI chats' }),
    ).toBeInTheDocument()
    const chatLink = screen.getByRole('link', { name: /Top 5 customers/ })
    expect(chatLink).toHaveAttribute('href', expect.stringContaining('/ask?chat='))

    await user.click(chatLink)
    expect(await screen.findByText('The top customer is Customer 42.')).toBeInTheDocument()
    expect(screen.getByText('Top 5 customers')).toBeInTheDocument()
    expect(screen.getByRole('table')).toBeInTheDocument()
  })
})
