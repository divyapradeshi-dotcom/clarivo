import ClarificationCard from './ClarificationCard'
import ErrorMessage from './ErrorMessage'
import ResultView from './ResultView'

export default function MessageBubble({
  message,
  disabled = false,
  onAnswerOption,
  onAnswerCustom,
}) {
  if (message.role === 'user') {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-indigo-600 px-4 py-2.5 text-sm leading-relaxed text-white shadow-sm sm:max-w-[75%]">
          {message.content}
        </div>
      </div>
    )
  }

  if (message.kind === 'system') {
    return (
      <div className="flex justify-center">
        <p className="rounded-full bg-slate-100 px-3.5 py-1 text-center text-xs text-slate-600">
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
          className="w-full max-w-[95%] sm:max-w-[90%]"
        />
      </div>
    )
  }

  return (
    <div className="flex justify-start">
      <div className="w-full max-w-[95%] rounded-2xl rounded-bl-md border border-slate-200 bg-white px-4 py-3.5 shadow-sm sm:max-w-[90%]">
        {message.kind === 'text' && (
          <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-800">
            {message.content}
          </p>
        )}

        {message.kind === 'result' && <ResultView message={message} />}

        {message.kind === 'clarification' && (
          <>
            <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-800">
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
      </div>
    </div>
  )
}
