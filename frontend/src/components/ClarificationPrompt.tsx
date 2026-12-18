import { Check, ListChecks } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import type { AskClarificationQuestion } from '@/lib/api'
import { cn } from '@/lib/utils'

interface ClarificationPromptProps {
  message: string
  questions: AskClarificationQuestion[]
  answers: Record<string, string>
  resolved: boolean
  skipped?: boolean
  disabled: boolean
  onAnswerChange: (questionId: string, value: string) => void
  onSubmit: () => void
  onSkip: () => void
}

export default function ClarificationPrompt({
  message,
  questions,
  answers,
  resolved,
  skipped = false,
  disabled,
  onAnswerChange,
  onSubmit,
  onSkip,
}: ClarificationPromptProps) {
  const allAnswered = questions.every((question) => (answers[question.id] ?? '').trim().length > 0)

  if (resolved) {
    return (
      <Card className="w-full max-w-3xl border-primary/20">
        <CardContent className="space-y-3 p-4 sm:p-5">
          <div className="flex items-start gap-2.5">
            <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
              <Check className="h-3.5 w-3.5" aria-hidden="true" />
            </div>
            <p className="text-sm leading-relaxed text-foreground">{message}</p>
          </div>
          <div className="space-y-2.5 rounded-lg border border-border bg-muted/30 p-3">
            {skipped ? (
              <div className="space-y-1">
                <p className="text-xs font-medium text-muted-foreground">Defaults used</p>
                <Badge variant="secondary" className="h-auto whitespace-normal text-left">
                  Last 30 days · Revenue · Overall
                </Badge>
              </div>
            ) : (
              questions.map((question) => {
                const answer = (answers[question.id] ?? '').trim()
                return (
                  <div key={question.id} className="space-y-1">
                    <p className="text-xs font-medium text-muted-foreground">{question.label}</p>
                    {answer ? (
                      <Badge
                        variant="secondary"
                        className="h-auto max-w-full whitespace-normal text-left"
                      >
                        {answer}
                      </Badge>
                    ) : (
                      <p className="text-xs text-muted-foreground">Not answered</p>
                    )}
                  </div>
                )
              })
            )}
          </div>
        </CardContent>
      </Card>
    )
  }

  const toggleOption = (question: AskClarificationQuestion, option: string) => {
    const current = answers[question.id] ?? ''
    if (!question.multiple) {
      onAnswerChange(question.id, current === option ? '' : option)
      return
    }
    const selected = current
      .split(' · ')
      .map((item) => item.trim())
      .filter(Boolean)
    const next = selected.includes(option)
      ? selected.filter((item) => item !== option)
      : [...selected, option]
    onAnswerChange(question.id, next.join(' · '))
  }

  return (
    <Card className="w-full max-w-3xl border-primary/20">
      <CardContent className="space-y-4 p-4 sm:p-5">
        <div className="flex items-start gap-2.5">
          <div className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary">
            <ListChecks className="h-3.5 w-3.5" aria-hidden="true" />
          </div>
          <p className="text-sm leading-relaxed text-foreground">{message}</p>
        </div>

        <div className="space-y-4">
          {questions.map((question) => {
            const answer = answers[question.id] ?? ''
            const answerParts = question.multiple
              ? answer
                  .split(' · ')
                  .map((item) => item.trim())
                  .filter(Boolean)
              : [answer]
            const selectedOptions = new Set(
              answerParts.filter((part) => question.options.includes(part)),
            )
            const isCustomAnswer = answer.trim().length > 0 && selectedOptions.size === 0
            return (
              <div key={question.id} className="space-y-2">
                <p className="text-sm font-medium text-foreground">{question.label}</p>
                <div className="flex flex-wrap gap-2" role="group" aria-label={question.label}>
                  {question.options.map((option) => {
                    const selected = selectedOptions.has(option)
                    return (
                      <Button
                        key={option}
                        type="button"
                        size="sm"
                        variant={selected ? 'default' : 'outline'}
                        className={cn(
                          'h-auto max-w-full rounded-full px-3 py-1.5 text-left text-xs font-normal whitespace-normal',
                          selected && 'font-medium',
                        )}
                        aria-pressed={selected}
                        disabled={disabled}
                        onClick={() => toggleOption(question, option)}
                      >
                        {option}
                      </Button>
                    )
                  })}
                </div>
                <Input
                  value={isCustomAnswer ? answer : ''}
                  onChange={(event) => onAnswerChange(question.id, event.target.value)}
                  placeholder="Or type your own answer"
                  aria-label={`Answer for: ${question.label}`}
                  disabled={disabled}
                  className="h-9 text-sm"
                />
              </div>
            )
          })}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
          <Button
            type="button"
            variant="link"
            size="sm"
            className="h-auto px-0 text-xs text-muted-foreground hover:text-foreground"
            onClick={onSkip}
            disabled={disabled}
          >
            Skip, use defaults
          </Button>
          <Button type="button" size="sm" onClick={onSubmit} disabled={disabled || !allAnswered}>
            Show results
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
