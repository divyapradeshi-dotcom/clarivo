import { useEffect, useRef } from 'react'
import ErrorMessage from './ErrorMessage'
import LoadingIndicator from './LoadingIndicator'
import MessageBubble from './MessageBubble'

const EXAMPLE_PROMPTS = ['Total revenue last month', 'Show me the sales performance']

export default function ChatWindow({
  messages,
  isSending,
  isLoadingHistory,
  error,
  onSend,
  onAnswerOption,
  onAnswerCustom,
  disabled,
}) {
  const scrollRef = useRef(null)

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
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-5">
        {isEmpty && (
          <div className="mt-10 rounded-2xl border border-slate-200 bg-white p-6 text-center shadow-sm sm:mt-16 sm:p-10">
            <h1 className="text-xl font-semibold tracking-tight text-slate-900 sm:text-2xl">
              Ask your data in plain English
            </h1>
            <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-slate-600">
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
                  className="focus-ring rounded-full border border-slate-200 bg-slate-50 px-3.5 py-1.5 text-sm text-slate-700 transition hover:border-indigo-300 hover:bg-indigo-50 hover:text-indigo-700 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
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
            <div className="rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 shadow-sm">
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
