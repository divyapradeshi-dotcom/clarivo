import { Bar, BarChart, Cell } from 'recharts'
import { Card } from '@/components/ui/card'
import { ChartContainer, ChartTooltip, ChartTooltipContent } from '@/components/ui/chart'
import type { ChatMessage } from '@/types/chat'

interface SessionStatsStripProps {
  messages: ChatMessage[]
}

const MINI_CHART_CONFIG = {
  rows: {
    label: 'Rows',
    color: '#2563eb',
  },
}

export default function SessionStatsStrip({ messages }: SessionStatsStripProps) {
  const resultMessages = messages.filter((m) => m.kind === 'result' && m.result)
  if (resultMessages.length === 0) return null

  const latestResult = resultMessages[resultMessages.length - 1]
  const latestRows =
    typeof latestResult.result?.row_count === 'number'
      ? latestResult.result.row_count
      : (latestResult.result?.rows?.length ?? 0)
  const latestCols = latestResult.result?.columns?.length ?? 0

  const clarificationCount = messages.filter((m) => m.kind === 'clarification').length
  const errorCount = messages.filter((m) => m.kind === 'error').length

  const chartData = resultMessages.slice(-7).map((msg, idx) => {
    const count =
      typeof msg.result?.row_count === 'number'
        ? msg.result.row_count
        : (msg.result?.rows?.length ?? 0)
    return {
      query: `Q${idx + 1}`,
      rows: count,
      isLatest: idx === Math.min(resultMessages.length, 7) - 1,
    }
  })

  return (
    <div className="border-b border-border bg-background px-4 py-3 sm:px-6">
      <div className="mx-auto max-w-4xl">
        <Card className="grid grid-cols-2 divide-y divide-border overflow-hidden sm:grid-cols-5 sm:divide-x sm:divide-y-0">
          <div className="px-4 py-3">
            <p className="text-xs font-medium text-muted-foreground">Queries run</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight tabular-nums text-foreground">
              {resultMessages.length}
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">this session</p>
          </div>

          <div className="px-4 py-3">
            <p className="text-xs font-medium text-muted-foreground">Latest rows</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight tabular-nums text-foreground">
              {latestRows.toLocaleString()}
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              {latestCols} {latestCols === 1 ? 'column' : 'columns'}
            </p>
          </div>

          <div className="px-4 py-3">
            <p className="text-xs font-medium text-muted-foreground">Clarifications</p>
            <p className="mt-1 text-2xl font-semibold tracking-tight tabular-nums text-foreground">
              {clarificationCount}
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">
              {clarificationCount === 0 ? 'direct match' : 'resolved'}
            </p>
          </div>

          <div className="px-4 py-3">
            <p className="text-xs font-medium text-muted-foreground">Query status</p>
            <p
              className={`mt-1 text-2xl font-semibold tracking-tight ${
                errorCount > 0 ? 'text-destructive' : 'text-emerald-600'
              }`}
            >
              {errorCount > 0 ? `${errorCount} err` : 'OK'}
            </p>
            <p className="mt-0.5 text-[11px] text-muted-foreground">read-only SQL</p>
          </div>

          <div className="col-span-2 flex flex-col justify-between px-4 py-3 sm:col-span-1">
            <p className="text-xs font-medium text-muted-foreground">Rows per query</p>
            <ChartContainer config={MINI_CHART_CONFIG} className="mt-1 w-full">
              <BarChart
                responsive
                style={{ width: '100%', height: 44 }}
                data={chartData}
                margin={{ top: 2, right: 2, left: 2, bottom: 0 }}
              >
                <ChartTooltip
                  cursor={{ fill: 'rgba(0,0,0,0.04)' }}
                  content={<ChartTooltipContent />}
                />
                <Bar dataKey="rows" radius={[3, 3, 0, 0]}>
                  {chartData.map((entry, idx) => (
                    <Cell
                      key={`cell-${idx}`}
                      fill={entry.isLatest ? '#2563eb' : '#cbd5e1'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ChartContainer>
          </div>
        </Card>
      </div>
    </div>
  )
}
