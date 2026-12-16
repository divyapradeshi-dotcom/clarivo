import { useId, useState } from 'react'

async function copyToClipboard(text) {
  if (
    typeof navigator !== 'undefined' &&
    navigator.clipboard &&
    typeof navigator.clipboard.writeText === 'function'
  ) {
    await navigator.clipboard.writeText(text)
    return
  }
  throw new Error('Clipboard is not available')
}

export default function SqlPanel({ sql, tablesUsed = [] }) {
  const [open, setOpen] = useState(false)
  const [copyState, setCopyState] = useState('idle')
  const panelId = useId()

  if (!sql) return null

  const handleCopy = async () => {
    try {
      await copyToClipboard(sql)
      setCopyState('copied')
    } catch {
      setCopyState('failed')
    }
  }

  return (
    <section className="mt-4 rounded-xl border border-slate-200 bg-slate-50">
      <div className="flex items-center justify-between gap-2 px-3 py-2">
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          aria-controls={panelId}
          className="focus-ring inline-flex items-center gap-1.5 rounded-md text-sm font-medium text-slate-700 transition hover:text-indigo-700"
        >
          <svg
            aria-hidden="true"
            viewBox="0 0 20 20"
            fill="currentColor"
            className={`h-4 w-4 transition-transform ${open ? 'rotate-90' : ''}`}
          >
            <path
              fillRule="evenodd"
              d="M7.21 14.77a.75.75 0 0 1 .02-1.06L11.168 10 7.23 6.29a.75.75 0 1 1 1.04-1.08l4.5 4.25a.75.75 0 0 1 0 1.08l-4.5 4.25a.75.75 0 0 1-1.06-.02Z"
              clipRule="evenodd"
            />
          </svg>
          {open ? 'Hide generated SQL' : 'Show generated SQL'}
        </button>
        {open && (
          <button
            type="button"
            onClick={handleCopy}
            className="focus-ring rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
          >
            {copyState === 'copied' ? 'Copied!' : copyState === 'failed' ? 'Copy failed' : 'Copy'}
          </button>
        )}
      </div>
      {open && (
        <div id={panelId} className="border-t border-slate-200 px-3 py-3">
          <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-lg bg-slate-900 p-3 font-mono text-xs leading-relaxed text-slate-100">
            <code>{sql}</code>
          </pre>
          {tablesUsed.length > 0 && (
            <p className="mt-2 text-xs text-slate-600">
              Tables used:{' '}
              <span className="font-mono text-slate-800">{tablesUsed.join(', ')}</span>
            </p>
          )}
        </div>
      )}
    </section>
  )
}
