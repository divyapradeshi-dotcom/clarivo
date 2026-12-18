import { useEffect, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, XAxis, YAxis } from 'recharts'
import { BarChart3, Table2 } from 'lucide-react'
import { Card, CardContent, CardHeader } from '@/components/ui/card'
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'
import ResultTable from '@/components/ResultTable'
import { buildChartModel, describeChart, MAX_CHART_POINTS } from '@/utils/chart'
import {
  formatAxisNumber,
  formatCategoryLabel,
  formatChartValue,
  humanizeField,
  truncateLabel,
} from '@/utils/format'
import type { ChartSpec, QueryResult } from '@/types/chat'

const AXIS_TICK = { fontSize: 11, fill: '#71717a' }
const AXIS_LABEL_STYLE = { fontSize: 11, fill: '#71717a' }

function tooltipFormatter(value: unknown, name: string): [string, string] {
  return [formatChartValue(value, name), humanizeField(name)]
}

function ViewToggle({
  view,
  onChange,
}: {
  view: 'chart' | 'table'
  onChange: (next: 'chart' | 'table') => void
}) {
  return (
    <div
      role="group"
      aria-label="Result view"
      className="inline-flex rounded-lg border border-border bg-muted/70 p-0.5"
    >
      {(
        [
          { id: 'chart', label: 'Chart', Icon: BarChart3 },
          { id: 'table', label: 'Table', Icon: Table2 },
        ] as const
      ).map(({ id, label, Icon }) => {
        const active = view === id
        return (
          <button
            key={id}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(id)}
            className={`focus-ring inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 text-xs font-medium transition cursor-pointer ${
              active
                ? 'bg-white text-foreground shadow-xs'
                : 'text-muted-foreground hover:text-foreground'
            }`}
          >
            <Icon className="h-3.5 w-3.5" aria-hidden="true" />
            {label}
          </button>
        )
      })}
    </div>
  )
}

const EMPTY_ARRAY: never[] = []

interface ChartViewProps {
  chart: ChartSpec | null
  result: QueryResult | null | undefined
  title?: string
}

export default function ChartView({ chart, result, title = 'Query results' }: ChartViewProps) {
  const columns = Array.isArray(result?.columns) ? result.columns : EMPTY_ARRAY
  const rows = Array.isArray(result?.rows) ? result.rows : EMPTY_ARRAY
  const model = useMemo(() => buildChartModel(chart, columns, rows), [chart, columns, rows])
  const [viewChoice, setViewChoice] = useState<'chart' | 'table' | null>(null)
  const view = model.ok ? (viewChoice ?? 'chart') : 'table'

  useEffect(() => {
    if (!model.ok && model.warn) {
      console.warn(`Clarivo: chart unavailable, falling back to the table. ${model.reason}`)
    }
  }, [model])

  const table = (
    <ResultTable
      columns={columns}
      rows={rows}
      rowCount={result?.row_count}
      truncated={Boolean(result?.truncated)}
      title={title}
    />
  )

  if (!model.ok) {
    return (
      <div className="space-y-2.5">
        {model.warn && (
          <p className="rounded-lg border border-border bg-muted/50 px-3 py-2 text-xs text-muted-foreground">
            The chart could not be drawn for this result, so the table is shown instead.
          </p>
        )}
        {table}
      </div>
    )
  }

  const showLegend = model.yFields.length > 1
  const yAxisLabel =
    model.yFields.length === 1 ? humanizeField(model.yFields[0]) : 'Value'
  const xAxisLabel = humanizeField(model.xField)

  const chartConfig: ChartConfig = {}
  model.series.forEach((s: { key: string; color: string }, idx: number) => {
    chartConfig[s.key] = {
      label: humanizeField(s.key),
      color: idx === 0 ? '#2563eb' : s.color,
    }
  })

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Visualization
        </p>
        <ViewToggle view={view} onChange={setViewChoice} />
      </div>

      {view === 'chart' && (
        <figure>
          <Card className="bg-white">
            <CardHeader className="pb-2">
              <figcaption className="text-sm font-medium text-foreground">
                {model.title || title}
              </figcaption>
            </CardHeader>
          <CardContent className="pt-0">
            <div role="img" aria-label={describeChart(model)} className="w-full">
              <ChartContainer config={chartConfig} className="w-full">
                {model.type === 'line' ? (
                  <LineChart
                    responsive
                    accessibilityLayer
                    style={{ width: '100%', height: 300 }}
                    data={model.points}
                    margin={{ top: 8, right: 16, bottom: 24, left: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" vertical={false} />
                    <XAxis
                      dataKey={model.xField}
                      tick={AXIS_TICK}
                      tickMargin={8}
                      height={48}
                      minTickGap={24}
                      tickFormatter={formatCategoryLabel}
                      label={{
                        value: xAxisLabel,
                        position: 'insideBottom',
                        offset: -14,
                        style: AXIS_LABEL_STYLE,
                      }}
                    />
                    <YAxis
                      width={64}
                      tick={AXIS_TICK}
                      tickMargin={4}
                      tickFormatter={formatAxisNumber}
                      label={{
                        value: yAxisLabel,
                        angle: -90,
                        position: 'insideLeft',
                        style: { ...AXIS_LABEL_STYLE, textAnchor: 'middle' },
                      }}
                    />
                    <ChartTooltip
                      content={
                        <ChartTooltipContent
                          formatter={tooltipFormatter}
                          labelFormatter={(l) => formatCategoryLabel(l)}
                        />
                      }
                    />
                    {showLegend && <ChartLegend content={<ChartLegendContent />} />}
                    {model.series.map((series: { key: string; color: string }, idx: number) => {
                      const strokeColor = idx === 0 ? '#2563eb' : series.color
                      return (
                        <Line
                          key={series.key}
                          type="monotone"
                          dataKey={series.key}
                          name={series.key}
                          stroke={strokeColor}
                          strokeWidth={2}
                          dot={
                            (model.points?.length ?? 0) <= 12
                              ? { r: 2.5, strokeWidth: 0, fill: strokeColor }
                              : false
                          }
                          activeDot={{ r: 4 }}
                        />
                      )
                    })}
                  </LineChart>
                ) : (
                  <BarChart
                    responsive
                    accessibilityLayer
                    style={{ width: '100%', height: 320 }}
                    data={model.points}
                    margin={{ top: 8, right: 16, bottom: 24, left: 4 }}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#e4e4e7" vertical={false} />
                    <XAxis
                      dataKey={model.xField}
                      tick={AXIS_TICK}
                      tickMargin={8}
                      height={48}
                      interval="preserveStartEnd"
                      tickFormatter={(value) => truncateLabel(formatCategoryLabel(value), 14)}
                      label={{
                        value: xAxisLabel,
                        position: 'insideBottom',
                        offset: -14,
                        style: AXIS_LABEL_STYLE,
                      }}
                    />
                    <YAxis
                      width={64}
                      tick={AXIS_TICK}
                      tickMargin={4}
                      tickFormatter={formatAxisNumber}
                      label={{
                        value: yAxisLabel,
                        angle: -90,
                        position: 'insideLeft',
                        style: { ...AXIS_LABEL_STYLE, textAnchor: 'middle' },
                      }}
                    />
                    <ChartTooltip
                      content={
                        <ChartTooltipContent
                          formatter={tooltipFormatter}
                          labelFormatter={(l) => formatCategoryLabel(l)}
                        />
                      }
                    />
                    {showLegend && <ChartLegend content={<ChartLegendContent />} />}
                    {model.series.map((series: { key: string; color: string }, idx: number) => (
                      <Bar
                        key={series.key}
                        dataKey={series.key}
                        name={series.key}
                        fill={idx === 0 ? '#2563eb' : series.color}
                        radius={[6, 6, 0, 0]}
                        maxBarSize={48}
                      />
                    ))}
                  </BarChart>
                )}
              </ChartContainer>
            </div>

            {model.pointsTruncated && (
              <p className="mt-2 text-xs text-muted-foreground">
                Showing the first {MAX_CHART_POINTS} of {model.totalPoints} points.
              </p>
            )}
          </CardContent>
        </Card>
        </figure>
      )}

      {table}
    </div>
  )
}
