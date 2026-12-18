import { Download, Plus } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { SidebarTrigger } from '@/components/ui/sidebar'

interface DashboardHeaderProps {
  title: string
  subtitle: string
  canExport: boolean
  onExportCsv: () => void
  onNewConversation: () => void
  disabled?: boolean
}

export default function DashboardHeader({
  title,
  subtitle,
  canExport,
  onExportCsv,
  onNewConversation,
  disabled = false,
}: DashboardHeaderProps) {
  return (
    <header className="flex shrink-0 items-center justify-between gap-4 border-b border-border bg-white px-4 py-3 sm:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <SidebarTrigger className="shrink-0" />
        <div className="min-w-0">
          <h1 className="truncate text-base font-semibold tracking-tight text-foreground sm:text-lg">
            {title}
          </h1>
          <p className="truncate text-xs text-muted-foreground">{subtitle}</p>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-2">
        <Button
          type="button"
          variant="outline"
          size="sm"
          onClick={onExportCsv}
          disabled={!canExport || disabled}
          title={canExport ? 'Export latest query result as CSV' : 'Run a query to export CSV'}
        >
          <Download className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Export CSV</span>
        </Button>

        <Button
          type="button"
          variant="default"
          size="sm"
          onClick={onNewConversation}
          disabled={disabled}
          className="md:hidden"
        >
          <Plus className="h-3.5 w-3.5" />
          <span>New chat</span>
        </Button>
      </div>
    </header>
  )
}
