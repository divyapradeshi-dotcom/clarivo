import { useEffect, useRef, useState } from 'react'
import { Send } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { Textarea } from '@/components/ui/textarea'

const MAX_TEXTAREA_HEIGHT = 160

interface MessageInputProps {
  onSend: (text: string) => void
  disabled?: boolean
  isSending?: boolean
  hasActiveClarification?: boolean
}

export default function MessageInput({
  onSend,
  disabled = false,
  isSending = false,
  hasActiveClarification = false,
}: MessageInputProps) {
  const [value, setValue] = useState('')
  const textareaRef = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = textareaRef.current
    if (!el) return
    el.style.height = 'auto'
    el.style.height = `${Math.min(el.scrollHeight, MAX_TEXTAREA_HEIGHT)}px`
  }, [value])

  const submit = () => {
    const text = value.trim()
    if (!text || disabled) return
    onSend(text)
    setValue('')
  }

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== 'Enter' || event.shiftKey) return
    if (event.nativeEvent?.isComposing) return
    event.preventDefault()
    submit()
  }

  const placeholder = isSending
    ? 'Waiting for Clarivo…'
    : hasActiveClarification
      ? 'Choose an option above or type your answer…'
      : 'Ask a question about your data…'

  return (
    <form
      onSubmit={(event) => {
        event.preventDefault()
        submit()
      }}
      className="border-t border-border bg-white px-4 py-3 sm:px-6"
    >
      <div className="mx-auto w-full max-w-4xl">
        <label htmlFor="chat-input" className="sr-only">
          Message Clarivo
        </label>
        <div className="flex items-end gap-2 rounded-xl border border-input bg-white p-2 shadow-xs transition focus-within:border-zinc-400 focus-within:ring-2 focus-within:ring-zinc-200">
          <Textarea
            id="chat-input"
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(event) => setValue(event.target.value)}
            onKeyDown={handleKeyDown}
            disabled={disabled}
            placeholder={placeholder}
            className="max-h-40 min-h-10 flex-1 resize-none border-0 bg-transparent px-2 py-2 text-sm leading-relaxed shadow-none focus-visible:ring-0"
          />
          <Button
            type="submit"
            disabled={disabled || !value.trim()}
            className="h-9 shrink-0 rounded-lg px-4"
          >
            <Send className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Send</span>
          </Button>
        </div>
        <p className="mt-1.5 px-1 text-[11px] text-muted-foreground">
          Enter to send · Shift+Enter for a new line
        </p>
      </div>
    </form>
  )
}
