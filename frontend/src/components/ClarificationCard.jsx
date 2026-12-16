import { useId, useState } from 'react'

function CustomAnswerForm({ questionText, onSubmit }) {
  const [text, setText] = useState('')
  const inputId = useId()

  const handleSubmit = (event) => {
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
      <input
        id={inputId}
        type="text"
        value={text}
        onChange={(event) => setText(event.target.value)}
        placeholder="Or type your own answer…"
        autoComplete="off"
        className="focus-ring min-w-0 flex-1 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
      />
      <button
        type="submit"
        disabled={!text.trim()}
        aria-label={`Send answer for: ${questionText}`}
        className="focus-ring inline-flex shrink-0 items-center justify-center rounded-lg bg-slate-800 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-slate-900 disabled:cursor-not-allowed disabled:bg-slate-300"
      >
        Send
      </button>
    </form>
  )
}

export default function ClarificationCard({
  message,
  disabled = false,
  onSelectOption,
  onAnswerCustom,
}) {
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
            className="rounded-xl border border-slate-200 bg-slate-50/70 p-3"
          >
            <legend className="px-1 text-sm font-medium text-slate-800">
              {questions.length > 1 ? `${index + 1}. ` : ''}
              {question.question}
            </legend>

            {options.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-2">
                {options.map((option) => {
                  const isChosen = question.answer?.selectedOption === option
                  return (
                    <button
                      key={option}
                      type="button"
                      onClick={() => onSelectOption(message.id, question.id, option)}
                      disabled={locked}
                      className={`focus-ring rounded-lg border px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed ${
                        isChosen
                          ? 'border-indigo-600 bg-indigo-600 text-white'
                          : 'border-slate-300 bg-white text-slate-700 hover:border-indigo-400 hover:bg-indigo-50 hover:text-indigo-700 disabled:opacity-50'
                      }`}
                    >
                      {option}
                      {isChosen && <span className="sr-only"> (selected)</span>}
                    </button>
                  )
                })}
              </div>
            )}

            {question.answer && (
              <p className="mt-2 text-xs text-slate-600">
                {isActive ? 'Selected: ' : 'Your answer: '}
                <span className="font-semibold text-slate-800">{chosen}</span>
              </p>
            )}

            {isActive && !question.answer && question.allowCustomInput !== false && (
              <CustomAnswerForm
                questionText={question.question}
                onSubmit={(text) => onAnswerCustom(message.id, question.id, text)}
              />
            )}

            {!isActive && !question.answer && (
              <p className="mt-2 text-xs text-slate-500">This question is no longer open.</p>
            )}
          </fieldset>
        )
      })}

      {isActive && questions.length > 1 && (
        <p className="text-xs leading-relaxed text-slate-500">
          Answer each question above. Your answers are sent together once every question has an
          answer.
        </p>
      )}
    </div>
  )
}
