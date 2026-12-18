import { useId, useState } from 'react'
import { Check, ChevronRight, Code2, Copy } from 'lucide-react'
import { Button } from '@/components/ui/button'

async function copyToClipboard(text: string) {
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

interface SqlPanelProps {
  sql?: string | null
  tablesUsed?: string[]
}

export default function SqlPanel({ sql, tablesUsed = [] }: SqlPanelProps) {
  const [open, setOpen] = useState(false)
  const [copyState, setCopyState] = useState<'idle' | 'copied' | 'failed'>('idle')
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
    <section className="mt-4 rounded-xl border border-border bg-muted/40">
      <div className="flex items-center justify-between gap-2 px-3 py-2">
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          aria-expanded={open}
          aria-controls={panelId}
          className="focus-ring inline-flex items-center gap-1.5 rounded-md text-xs font-medium text-foreground/80 transition hover:text-foreground cursor-pointer"
        >
          <ChevronRight
            aria-hidden="true"
            className={`h-3.5 w-3.5 text-muted-foreground transition-transform ${
              open ? 'rotate-90' : ''
            }`}
          />
          <Code2 aria-hidden="true" className="h-3.5 w-3.5 text-muted-foreground" />
          <span>{open ? 'Hide generated SQL' : 'Show generated SQL'}</span>
        </button>

        {open && (
          <Button type="button" variant="outline" size="sm" onClick={handleCopy} className="h-7 px-2.5 text-xs">
            {copyState === 'copied' ? (
              <>
                <Check className="h-3 w-3 text-emerald-600" />
                Copied!
              </>
            ) : copyState === 'failed' ? (
              'Copy failed'
            ) : (
              <>
                <Copy className="h-3 w-3" />
                Copy
              </>
            )}
          </Button>
        )}
      </div>

      {open && (
        <div id={panelId} className="border-t border-border px-3 py-3">
          <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-lg bg-zinc-950 p-3 font-mono text-xs leading-relaxed text-zinc-100">
            <code>{sql}</code>
          </pre>
          {tablesUsed.length > 0 && (
            <p className="mt-2 text-xs text-muted-foreground">
              Tables used:{' '}
              <span className="font-mono text-foreground">{tablesUsed.join(', ')}</span>
            </p>
          )}
        </div>
      )}
    </section>
  )
}
