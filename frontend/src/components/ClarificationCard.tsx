import { useId, useState } from 'react'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import type { ChatMessage } from '@/types/chat'

function CustomAnswerForm({
  questionText,
  onSubmit,
}: {
  questionText: string
  onSubmit: (text: string) => void
}) {
  const [text, setText] = useState('')
  const inputId = useId()

  const handleSubmit = (event: React.FormEvent) => {
    event.preventDefault()
    const trimmed = text.trim()
    if (!trimmed) return
    onSubmit(trimmed)
    setText('')
  }

  return (
    <form onSubmit={handleSubmit} className="mt-2.5 flex flex-col gap-2 sm:flex-row">
      <label htmlFor={inputId} className="sr-only">
        Type your own answer for: {questionText}
      </label>
      <Input
        id={inputId}
        type="text"
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder="Or type your own answer…"
        autoComplete="off"
        className="h-8 flex-1 text-sm"
      />
      <Button
        type="submit"
        size="sm"
        disabled={!text.trim()}
        aria-label={`Send answer for: ${questionText}`}
        className="h-8 shrink-0"
      >
        Send
      </Button>
    </form>
  )
}

interface ClarificationCardProps {
  message: ChatMessage
  disabled?: boolean
  onSelectOption: (messageId: string, questionId: string, option: string) => void
  onAnswerCustom: (messageId: string, questionId: string, text: string) => void
}

export default function ClarificationCard({
  message,
  disabled = false,
  onSelectOption,
  onAnswerCustom,
}: ClarificationCardProps) {
  const isActive = Boolean(message.clarificationActive)
  const questions = Array.isArray(message.questions) ? message.questions : []

  return (
    <div className="mt-3 space-y-3">
      {questions.map((question, index) => {
        const locked = !isActive || disabled || Boolean(question.answer)
        const chosen = question.answer
          ? (question.answer.customInput ?? question.answer.selectedOption)
          : null
        const options = Array.isArray(question.options) ? question.options : []

        return (
          <fieldset
            key={question.id}
            disabled={locked}
            className="rounded-xl border border-border bg-muted/40 p-3"
          >
            <legend className="px-1 text-sm font-medium text-foreground">
              {questions.length > 1 ? `${index + 1}. ` : ''}
              {question.question}
            </legend>

            {options.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-2">
                {options.map((option) => {
                  const isChosen = question.answer?.selectedOption === option
                  return (
                    <Button
                      key={option}
                      type="button"
                      variant={isChosen ? 'default' : 'outline'}
                      size="sm"
                      onClick={() => onSelectOption(message.id, question.id, option)}
                      disabled={locked}
                      className="h-8 rounded-lg"
                    >
                      {option}
                      {isChosen && <span className="sr-only"> (selected)</span>}
                    </Button>
                  )
                })}
              </div>
            )}

            {question.answer && (
              <p className="mt-2 text-xs text-muted-foreground">
                {isActive ? 'Selected: ' : 'Your answer: '}
                <span className="font-semibold text-foreground">{chosen}</span>
              </p>
            )}

            {isActive && !question.answer && question.allowCustomInput !== false && (
              <CustomAnswerForm
                questionText={question.question}
                onSubmit={(text) => onAnswerCustom(message.id, question.id, text)}
              />
            )}

            {!isActive && !question.answer && (
              <p className="mt-2 text-xs text-muted-foreground">This question is no longer open.</p>
            )}
          </fieldset>
        )
      })}

      {isActive && questions.length > 1 && (
        <p className="text-xs leading-relaxed text-muted-foreground">
          Answer each question above. Your answers are sent together once every question has an
          answer.
        </p>
      )}
    </div>
  )
}
