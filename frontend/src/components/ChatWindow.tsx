import { useEffect, useRef } from 'react'
import { Sparkles, ArrowRight } from 'lucide-react'
import { Card, CardContent } from '@/components/ui/card'
import ErrorMessage from '@/components/ErrorMessage'
import LoadingIndicator from '@/components/LoadingIndicator'
import MessageBubble from '@/components/MessageBubble'
import type { ChatMessage } from '@/types/chat'

const EXAMPLE_PROMPTS = ['Total revenue last month', 'Show me the sales performance']

interface ChatWindowProps {
  messages: ChatMessage[]
  isSending: boolean
  isLoadingHistory: boolean
  error: { message: string; retry?: () => void } | null
  onSend: (text: string) => void
  onAnswerOption: (messageId: string, questionId: string, option: string) => void
  onAnswerCustom: (messageId: string, questionId: string, text: string) => void
  disabled?: boolean
}

export default function ChatWindow({
  messages,
  isSending,
  isLoadingHistory,
  error,
  onSend,
  onAnswerOption,
  onAnswerCustom,
  disabled = false,
}: ChatWindowProps) {
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const el = scrollRef.current
    if (el) el.scrollTop = el.scrollHeight
  }, [messages, isSending, error, isLoadingHistory])

  const isEmpty = messages.length === 0 && !isSending && !isLoadingHistory && !error

  return (
    <div
      ref={scrollRef}
      className="flex-1 overflow-y-auto px-4 py-6 sm:px-6"
      role="log"
      aria-label="Conversation"
    >
      <div className="mx-auto flex w-full max-w-4xl flex-col gap-5">
        {isEmpty && (
          <Card className="mt-8 bg-white sm:mt-14">
            <CardContent className="p-6 text-center sm:p-10">
              <div className="mx-auto mb-4 flex h-10 w-10 items-center justify-center rounded-xl bg-zinc-900 text-white shadow-xs">
                <Sparkles className="h-5 w-5" />
              </div>
              <h2 className="text-xl font-semibold tracking-tight text-foreground sm:text-2xl">
                Ask your data in plain English
              </h2>
              <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted-foreground">
                Clarivo turns your question into a safe, read-only SQL query and explains the answer.
                No SQL required.
              </p>
              <div className="mt-6 flex flex-wrap justify-center gap-2">
                {EXAMPLE_PROMPTS.map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => onSend(prompt)}
                    disabled={disabled}
                    className="focus-ring inline-flex items-center gap-1.5 rounded-full border border-border bg-muted/60 px-3.5 py-1.5 text-sm text-foreground transition hover:border-zinc-400 hover:bg-muted disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer"
                  >
                    <span>{prompt}</span>
                    <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
                  </button>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {isLoadingHistory && (
          <div className="mt-10 flex justify-center">
            <LoadingIndicator label="Loading conversation…" />
          </div>
        )}

        {messages.map((message) => (
          <MessageBubble
            key={message.id}
            message={message}
            disabled={disabled}
            onAnswerOption={onAnswerOption}
            onAnswerCustom={onAnswerCustom}
          />
        ))}

        {isSending && (
          <div className="flex justify-start">
            <div className="rounded-xl rounded-bl-sm border border-border bg-white px-4 py-3 shadow-[0_1px_2px_rgba(0,0,0,0.03)]">
              <LoadingIndicator label="Thinking…" />
            </div>
          </div>
        )}

        {error && (
          <ErrorMessage
            title="Something went wrong"
            message={error.message}
            onRetry={error.retry}
            retryLabel="Try again"
          />
        )}
      </div>
    </div>
  )
}
