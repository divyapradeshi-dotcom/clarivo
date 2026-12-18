import { Info } from 'lucide-react'
import ChartView from '@/components/ChartView'
import KpiCard from '@/components/KpiCard'
import ResultTable from '@/components/ResultTable'
import SqlPanel from '@/components/SqlPanel'
import { humanizeField } from '@/utils/format'
import type { ChatMessage } from '@/types/chat'

export default function ResultView({ message }: { message: ChatMessage }) {
  const {
    summary,
    content,
    assumptions = [],
    result,
    chart = null,
    fromHistory = false,
    sql = null,
    tablesUsed = [],
  } = message

  const summaryText = summary || content || ''
  const columns = Array.isArray(result?.columns) ? result.columns : []
  const rows = Array.isArray(result?.rows) ? result.rows : []
  const rowCount = typeof result?.row_count === 'number' ? result.row_count : rows.length
  const truncated = Boolean(result?.truncated)

  const chartType = chart?.chart_type
  const isChartType = chartType === 'line' || chartType === 'bar'
  const kpis =
    chartType === 'kpi'
      ? Array.isArray(chart?.kpis)
        ? chart.kpis
        : chart?.kpi
          ? [chart.kpi]
          : []
      : []

  const tableTitle = (typeof chart?.title === 'string' && chart.title.trim()) || 'Query results'

  const table = (
    <ResultTable
      columns={columns}
      rows={rows}
      rowCount={rowCount}
      truncated={truncated}
      title={tableTitle}
    />
  )

  return (
    <div className="space-y-4">
      {summaryText && (
        <p className="whitespace-pre-wrap break-words text-sm leading-relaxed text-foreground">
          {summaryText}
        </p>
      )}

      {assumptions.length > 0 && (
        <div className="rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-3">
          <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-amber-800">
            <Info className="h-3.5 w-3.5" aria-hidden="true" />
            Assumptions &amp; defaults applied
          </p>
          <ul className="mt-1.5 list-disc space-y-1 pl-5 text-sm leading-relaxed text-amber-900">
            {assumptions.map((item, index) => (
              <li key={index} className="break-words">
                {String(item)}
              </li>
            ))}
          </ul>
        </div>
      )}

      {kpis.length > 0 && (
        <div className={`grid gap-3 ${kpis.length > 1 ? 'sm:grid-cols-2' : 'grid-cols-1'}`}>
          {kpis.map((kpi, index) => (
            <KpiCard
              key={`${kpi?.label ?? 'kpi'}-${index}`}
              label={
                kpi?.label ||
                humanizeField(chart?.y_fields?.[0] ?? '') ||
                'Result'
              }
              value={kpi?.value ?? null}
              unit={kpi?.unit ?? null}
            />
          ))}
        </div>
      )}

      {isChartType ? (
        <ChartView chart={chart} result={result} title={tableTitle} />
      ) : (
        table
      )}

      {fromHistory && (
        <p className="text-xs leading-relaxed text-muted-foreground">
          This result was rebuilt from saved history, which stores only a small sample of rows and
          limited chart details.
        </p>
      )}

      <SqlPanel sql={sql} tablesUsed={tablesUsed} />
    </div>
  )
}
