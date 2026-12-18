import ClarificationCard from '@/components/ClarificationCard'
import ErrorMessage from '@/components/ErrorMessage'
import ResultView from '@/components/ResultView'
import { Card } from '@/components/ui/card'
import type { ChatMessage } from '@/types/chat'

interface MessageBubbleProps {
  message: ChatMessage
  disabled?: boolean
  onAnswerOption: (messageId: string, questionId: string, option: string) => void
  onAnswerCustom: (messageId: string, questionId: string, text: string) => void
}

export default function MessageBubble({
  message,
  disabled = false,
  onAnswerOption,
  onAnswerCustom,
}: MessageBubbleProps) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-sm bg-zinc-900 px-4 py-2.5 text-sm leading-relaxed text-white shadow-xs sm:max-w-[75%]">
          {message.content}
        </div>
      </div>
    )
  }

  if (message.kind === 'system') {
    return (
      <div className="flex justify-center">
        <p className="rounded-full border border-border bg-white px-3.5 py-1 text-center text-xs text-muted-foreground">
          {message.content}
        </p>
      </div>
    )
  }

  if (message.kind === 'error') {
    return (
      <div className="flex justify-start">
        <ErrorMessage
          title="Request not completed"
          message={message.content}
          className="w-full max-w-[95%] sm:max-w-[92%]"
        />
      </div>
    )
  }

  return (
    <div className="flex justify-start">
      <Card className="w-full max-w-[95%] rounded-2xl rounded-bl-sm bg-white px-4 py-4 sm:max-w-[92%] sm:px-5">
        {message.kind === 'text' && (
          <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-foreground">
            {message.content}
          </p>
        )}

        {message.kind === 'result' && <ResultView message={message} />}

        {message.kind === 'clarification' && (
          <>
            <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-foreground">
              {message.content}
            </p>
            <ClarificationCard
              message={message}
              disabled={disabled}
              onSelectOption={onAnswerOption}
              onAnswerCustom={onAnswerCustom}
            />
          </>
        )}
      </Card>
    </div>
  )
}
