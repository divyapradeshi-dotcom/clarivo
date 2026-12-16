function formatTimestamp(value) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

export default function ConversationSidebar({
  conversations,
  activeId,
  onSelect,
  onNew,
  disabled = false,
  isOpen = false,
  onClose,
}) {
  return (
    <aside
      aria-label="Conversations"
      className={`fixed inset-y-0 left-0 z-30 flex w-72 max-w-[85vw] flex-col border-r border-slate-200 bg-white transition-transform duration-200 ease-out md:static md:z-auto md:w-72 md:max-w-none md:translate-x-0 ${
        isOpen ? 'translate-x-0' : 'invisible -translate-x-full md:visible'
      }`}
    >
      <div className="flex items-center justify-between px-4 pb-3 pt-4">
        <div>
          <p className="text-lg font-semibold tracking-tight text-slate-900">Clarivo</p>
          <p className="text-xs text-slate-500">Ask your data in plain English</p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close conversation history"
          className="focus-ring rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 md:hidden"
        >
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="currentColor" className="h-5 w-5">
            <path d="M6.28 5.22a.75.75 0 0 0-1.06 1.06L8.94 10l-3.72 3.72a.75.75 0 1 0 1.06 1.06L10 11.06l3.72 3.72a.75.75 0 1 0 1.06-1.06L11.06 10l3.72-3.72a.75.75 0 0 0-1.06-1.06L10 8.94 6.28 5.22Z" />
          </svg>
        </button>
      </div>

      <div className="px-3">
        <button
          type="button"
          onClick={onNew}
          disabled={disabled}
          className="focus-ring flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-3 py-2.5 text-sm font-medium text-white transition hover:bg-indigo-700 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="currentColor" className="h-4 w-4">
            <path d="M10.75 4.75a.75.75 0 0 0-1.5 0v4.5h-4.5a.75.75 0 0 0 0 1.5h4.5v4.5a.75.75 0 0 0 1.5 0v-4.5h4.5a.75.75 0 0 0 0-1.5h-4.5v-4.5Z" />
          </svg>
          New conversation
        </button>
      </div>

      <nav aria-label="Conversation history" className="mt-4 flex-1 overflow-y-auto px-3 pb-4">
        <h2 className="px-2 pb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
          Recent conversations
        </h2>
        {conversations.length === 0 ? (
          <p className="rounded-xl border border-dashed border-slate-200 px-3 py-4 text-xs leading-relaxed text-slate-500">
            No conversations yet. Ask a question to start one.
          </p>
        ) : (
          <ul className="space-y-1">
            {conversations.map((conversation) => {
              const isActive = conversation.id === activeId
              return (
                <li key={conversation.id}>
                  <button
                    type="button"
                    onClick={() => onSelect(conversation.id)}
                    disabled={disabled}
                    aria-current={isActive ? 'true' : undefined}
                    className={`focus-ring flex w-full items-start gap-2 rounded-lg px-3 py-2 text-left text-sm transition disabled:cursor-not-allowed disabled:opacity-60 ${
                      isActive
                        ? 'bg-indigo-50 text-indigo-800'
                        : 'text-slate-700 hover:bg-slate-100'
                    }`}
                  >
                    <span className="min-w-0 flex-1">
                      <span className="block truncate font-medium">{conversation.title}</span>
                      <span className="mt-0.5 block text-xs text-slate-400">
                        {formatTimestamp(conversation.updatedAt)}
                      </span>
                    </span>
                  </button>
                </li>
              )
            })}
          </ul>
        )}
      </nav>

      <p className="border-t border-slate-100 px-4 py-3 text-[11px] leading-relaxed text-slate-400">
        Conversation history is stored in this browser for now.
      </p>
    </aside>
  )
}
