import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ClarificationCard from './ClarificationCard'

function makeMessage(overrides = {}) {
  return {
    id: 'm1',
    role: 'assistant',
    kind: 'clarification',
    content: 'Please clarify the following before I proceed:',
    questions: [
      {
        id: 'q-metric',
        question: 'Which metric should be used?',
        options: ['Revenue', 'Order count'],
        allowCustomInput: true,
        answer: null,
      },
      {
        id: 'q-time',
        question: 'Which time period?',
        options: ['Last month', 'This year'],
        allowCustomInput: true,
        answer: null,
      },
    ],
    clarificationActive: true,
    assumptions: [],
    ...overrides,
  }
}

describe('ClarificationCard', () => {
  it('renders every question and reports clicked options', async () => {
    const user = userEvent.setup()
    const onSelectOption = vi.fn()
    render(
      <ClarificationCard
        message={makeMessage()}
        onSelectOption={onSelectOption}
        onAnswerCustom={vi.fn()}
      />,
    )

    expect(
      screen.getByRole('group', { name: '1. Which metric should be used?' }),
    ).toBeInTheDocument()
    expect(screen.getByRole('group', { name: '2. Which time period?' })).toBeInTheDocument()
    expect(screen.getByText(/Answer each question above/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Revenue' }))
    expect(onSelectOption).toHaveBeenCalledWith('m1', 'q-metric', 'Revenue')

    await user.click(screen.getByRole('button', { name: 'Last month' }))
    expect(onSelectOption).toHaveBeenCalledWith('m1', 'q-time', 'Last month')
  })

  it('supports typed free-text answers when allow_custom_input is enabled', async () => {
    const user = userEvent.setup()
    const onAnswerCustom = vi.fn()
    render(
      <ClarificationCard
        message={makeMessage()}
        onSelectOption={vi.fn()}
        onAnswerCustom={onAnswerCustom}
      />,
    )

    const input = screen.getByLabelText('Type your own answer for: Which metric should be used?')
    await user.type(input, 'Average order value')
    await user.click(
      screen.getByRole('button', { name: 'Send answer for: Which metric should be used?' }),
    )

    expect(onAnswerCustom).toHaveBeenCalledWith('m1', 'q-metric', 'Average order value')
  })

  it('hides the free-text input when allowCustomInput is false', () => {
    const message = makeMessage()
    message.questions[0].allowCustomInput = false
    render(
      <ClarificationCard message={message} onSelectOption={vi.fn()} onAnswerCustom={vi.fn()} />,
    )

    expect(
      screen.queryByLabelText('Type your own answer for: Which metric should be used?'),
    ).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Revenue' })).toBeEnabled()
  })

  it('disables the chosen question buttons so it cannot be answered twice', async () => {
    const user = userEvent.setup()
    const onSelectOption = vi.fn()
    const message = makeMessage()
    message.questions[0].answer = { selectedOption: 'Revenue', customInput: null }
    render(
      <ClarificationCard
        message={message}
        onSelectOption={onSelectOption}
        onAnswerCustom={vi.fn()}
      />,
    )

    const revenueButton = screen.getByRole('button', { name: /Revenue/ })
    expect(revenueButton).toBeDisabled()
    expect(screen.getByText(/Selected:/)).toBeInTheDocument()
    await user.click(revenueButton)
    expect(onSelectOption).not.toHaveBeenCalled()

    // The second question is still open until it is answered.
    expect(screen.getByRole('button', { name: 'Last month' })).toBeEnabled()
  })

  it('disables all buttons once the clarification is no longer active', () => {
    const message = makeMessage({ clarificationActive: false })
    message.questions[0].answer = { selectedOption: 'Revenue', customInput: null }
    render(
      <ClarificationCard message={message} onSelectOption={vi.fn()} onAnswerCustom={vi.fn()} />,
    )

    expect(screen.getByRole('button', { name: /Revenue/ })).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Last month' })).toBeDisabled()
    expect(screen.getByText('Your answer:')).toBeInTheDocument()
    expect(screen.getByText('This question is no longer open.')).toBeInTheDocument()
    expect(screen.queryByPlaceholderText('Or type your own answer…')).not.toBeInTheDocument()
  })
})
