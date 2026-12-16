import { useState } from 'react'
import ChatWindow from './components/ChatWindow'
import ConversationSidebar from './components/ConversationSidebar'
import MessageInput from './components/MessageInput'
import { useChat } from './hooks/useChat'
import { useConversations } from './hooks/useConversations'

export default function App() {
  const { conversations, rememberConversation, touchConversation } = useConversations()
  const chat = useChat({ rememberConversation, touchConversation })
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const isBusy = chat.isSending || chat.isLoadingHistory
  const hasActiveClarification = chat.messages.some(
    (message) => message.kind === 'clarification' && message.clarificationActive,
  )

  const handleNewConversation = () => {
    chat.startNewConversation()
    setSidebarOpen(false)
  }

  const handleSelectConversation = (id) => {
    setSidebarOpen(false)
    chat.openConversation(id)
  }

  return (
    <div className="flex h-dvh overflow-hidden bg-slate-50 text-slate-900">
      {sidebarOpen && (
        <button
          type="button"
          aria-label="Close conversation history"
          onClick={() => setSidebarOpen(false)}
          className="fixed inset-0 z-20 cursor-default bg-slate-900/40 md:hidden"
        />
      )}

      <ConversationSidebar
        conversations={conversations}
        activeId={chat.conversationId}
        onSelect={handleSelectConversation}
        onNew={handleNewConversation}
        disabled={isBusy}
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-slate-200 bg-white px-4 py-3 md:hidden">
          <button
            type="button"
            onClick={() => setSidebarOpen(true)}
            aria-label="Open conversation history"
            className="focus-ring rounded-lg p-1.5 text-slate-600 transition hover:bg-slate-100"
          >
            <svg aria-hidden="true" viewBox="0 0 20 20" fill="currentColor" className="h-5 w-5">
              <path
                fillRule="evenodd"
                d="M2 4.75A.75.75 0 0 1 2.75 4h14.5a.75.75 0 0 1 0 1.5H2.75A.75.75 0 0 1 2 4.75Zm0 5.25a.75.75 0 0 1 .75-.75h14.5a.75.75 0 0 1 0 1.5H2.75A.75.75 0 0 1 2 10Zm0 5.25a.75.75 0 0 1 .75-.75h14.5a.75.75 0 0 1 0 1.5H2.75a.75.75 0 0 1-.75-.75Z"
                clipRule="evenodd"
              />
            </svg>
          </button>
          <span className="text-base font-semibold tracking-tight text-slate-900">Clarivo</span>
          <button
            type="button"
            onClick={handleNewConversation}
            disabled={isBusy}
            className="focus-ring ml-auto rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
          >
            New chat
          </button>
        </header>

        <ChatWindow
          messages={chat.messages}
          isSending={chat.isSending}
          isLoadingHistory={chat.isLoadingHistory}
          error={chat.error}
          onSend={chat.sendMessage}
          onAnswerOption={chat.answerOption}
          onAnswerCustom={chat.answerCustom}
          disabled={isBusy}
        />

        <MessageInput
          onSend={chat.sendMessage}
          disabled={isBusy}
          isSending={chat.isSending}
          hasActiveClarification={hasActiveClarification}
        />
      </div>
    </div>
  )
}
