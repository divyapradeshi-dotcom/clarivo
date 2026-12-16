import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import MessageBubble from './MessageBubble'

const columns = [
  { name: 'name', data_type: 'text' },
  { name: 'value', data_type: 'numeric' },
]
const rows = Array.from({ length: 12 }, (_, index) => ({ name: `Row ${index}`, value: index }))
const sql = 'SELECT name, value FROM example_table LIMIT 12'

function makeResultMessage(overrides = {}) {
  return {
    id: 'm-result',
    role: 'assistant',
    kind: 'result',
    content: 'Total value is 66.',
    summary: 'Total value is 66.',
    assumptions: ['Revenue means total payment value.'],
    sql,
    result: { columns, rows, row_count: 12, truncated: false },
    questions: [],
    clarificationActive: false,
    fromHistory: false,
    createdAt: null,
    ...overrides,
  }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('MessageBubble', () => {
  it('renders user messages as plain text', () => {
    render(
      <MessageBubble
        message={{
          id: 'u1',
          role: 'user',
          kind: 'text',
          content: 'total revenue last month',
          questions: [],
          clarificationActive: false,
          assumptions: [],
        }}
      />,
    )

    expect(screen.getByText('total revenue last month')).toBeInTheDocument()
  })

  it('renders summary, assumptions, the paginated result table and collapsed SQL', async () => {
    const user = userEvent.setup()
    const writeText = vi.fn().mockResolvedValue(undefined)
    render(<MessageBubble message={makeResultMessage()} />)

    expect(screen.getByText('Total value is 66.')).toBeInTheDocument()
    expect(screen.getByText(/Assumptions & defaults applied/)).toBeInTheDocument()
    expect(screen.getByText('Revenue means total payment value.')).toBeInTheDocument()

    expect(screen.getByText('Row 0')).toBeInTheDocument()
    expect(screen.getByText('Row 9')).toBeInTheDocument()
    expect(screen.queryByText('Row 10')).not.toBeInTheDocument()
    expect(screen.getByText('Showing 1–10 of 12 rows')).toBeInTheDocument()
    expect(screen.queryByText(/Preview/)).not.toBeInTheDocument()

    // The SQL panel lives inside ResultView only, so there is exactly one toggle.
    const toggle = screen.getByRole('button', { name: 'Show generated SQL' })
    expect(toggle).toHaveAttribute('aria-expanded', 'false')
    expect(screen.queryByText(sql)).not.toBeInTheDocument()

    Object.defineProperty(navigator, 'clipboard', {
      value: { writeText },
      configurable: true,
    })
    await user.click(toggle)

    expect(toggle).toHaveAttribute('aria-expanded', 'true')
    expect(toggle).toHaveTextContent('Hide generated SQL')
    expect(screen.getByText(sql)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Copy' }))
    expect(writeText).toHaveBeenCalledWith(sql)
    expect(await screen.findByText('Copied!')).toBeInTheDocument()
  })

  it('shows a friendly error bubble and renders any text as text only', () => {
    const { container } = render(
      <MessageBubble
        message={{
          id: 'e1',
          role: 'assistant',
          kind: 'error',
          content: '<script>alert("x")</script> Sorry, that is not allowed.',
          questions: [],
          clarificationActive: false,
          assumptions: [],
        }}
      />,
    )

    const alert = screen.getByRole('alert')
    expect(alert).toBeInTheDocument()
    expect(alert).toHaveTextContent('Request not completed')
    expect(alert).toHaveTextContent('<script>alert("x")</script> Sorry, that is not allowed.')
    expect(container.querySelector('script')).toBeNull()
  })

  it('renders a plain assistant text bubble when there is no result data', () => {
    render(
      <MessageBubble
        message={{
          id: 't1',
          role: 'assistant',
          kind: 'text',
          content: 'Hello! Ask me about orders or revenue.',
          questions: [],
          clarificationActive: false,
          assumptions: [],
        }}
      />,
    )

    expect(screen.getByText('Hello! Ask me about orders or revenue.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show generated SQL' })).not.toBeInTheDocument()
  })
})
