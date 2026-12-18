import { MessageSquare, Plus, Database } from 'lucide-react'
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  useSidebar,
} from '@/components/ui/sidebar'
import { Button } from '@/components/ui/button'
import { Badge } from '@/components/ui/badge'
import type { ConversationSummary } from '@/types/chat'

function formatTimestamp(value?: string) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''
  const now = new Date()
  if (date.toDateString() === now.toDateString()) {
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }
  return date.toLocaleDateString([], { month: 'short', day: 'numeric' })
}

interface ConversationSidebarProps {
  conversations: ConversationSummary[]
  activeId: string | null
  onSelect: (id: string) => void
  onNew: () => void
  disabled?: boolean
}

export default function ConversationSidebar({
  conversations,
  activeId,
  onSelect,
  onNew,
  disabled = false,
}: ConversationSidebarProps) {
  const { setOpenMobile } = useSidebar()

  const handleSelect = (id: string) => {
    setOpenMobile(false)
    onSelect(id)
  }

  const handleNew = () => {
    setOpenMobile(false)
    onNew()
  }

  return (
    <Sidebar aria-label="Conversations">
      <SidebarHeader className="pb-3 pt-4">
        <div className="flex items-center gap-2.5">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-zinc-900 text-white shadow-xs">
            <Database className="h-4 w-4" />
          </div>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold tracking-tight text-foreground">
              Clarivo
            </p>
            <p className="truncate text-[11px] text-muted-foreground">
              Analytics · Natural Language SQL
            </p>
          </div>
        </div>

        <Button
          type="button"
          onClick={handleNew}
          disabled={disabled}
          className="mt-2 w-full justify-center gap-2 rounded-lg"
        >
          <Plus className="h-4 w-4" />
          New conversation
        </Button>
      </SidebarHeader>

      <SidebarContent>
        <SidebarGroup>
          <div className="flex items-center justify-between px-2.5 py-1">
            <SidebarGroupLabel className="p-0">Recent conversations</SidebarGroupLabel>
            {conversations.length > 0 && (
              <Badge variant="secondary" className="h-5 px-1.5 text-[10px] tabular-nums">
                {conversations.length}
              </Badge>
            )}
          </div>

          <SidebarGroupContent>
            {conversations.length === 0 ? (
              <p className="mx-1 rounded-lg border border-dashed border-border bg-white/60 px-3 py-4 text-xs leading-relaxed text-muted-foreground">
                No conversations yet. Ask a question to start one.
              </p>
            ) : (
              <SidebarMenu>
                {conversations.map((conversation) => {
                  const isActive = conversation.id === activeId
                  return (
                    <SidebarMenuItem key={conversation.id}>
                      <SidebarMenuButton
                        type="button"
                        isActive={isActive}
                        disabled={disabled}
                        onClick={() => handleSelect(conversation.id)}
                        className="items-start py-2"
                      >
                        <MessageSquare className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-sm leading-snug">
                            {conversation.title}
                          </span>
                          <span className="mt-0.5 block text-[11px] text-muted-foreground">
                            {formatTimestamp(conversation.updatedAt)}
                          </span>
                        </span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  )
                })}
              </SidebarMenu>
            )}
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter>
        <p className="text-[11px] leading-relaxed text-muted-foreground">
          Conversation history is stored in this browser.
        </p>
      </SidebarFooter>
    </Sidebar>
  )
}
