import { useEffect, useMemo, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import ResultTable from './ResultTable'
import { buildChartModel, describeChart, MAX_CHART_POINTS } from '../utils/chart'
import {
  formatAxisNumber,
  formatCategoryLabel,
  formatChartValue,
  humanizeField,
  truncateLabel,
} from '../utils/format'

const AXIS_TICK = { fontSize: 11, fill: '#475569' }
const AXIS_LABEL_STYLE = { fontSize: 11, fill: '#64748b' }
const TOOLTIP_STYLE = {
  borderRadius: 10,
  borderColor: '#e2e8f0',
  fontSize: 12,
  boxShadow: '0 4px 12px rgb(15 23 42 / 0.08)',
}
const LEGEND_STYLE = { fontSize: 12, paddingTop: 8 }

function tooltipFormatter(value, name) {
  return [formatChartValue(value, name), humanizeField(name)]
}

function ViewToggle({ view, onChange }) {
  return (
    <div
      role="group"
      aria-label="Result view"
      className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5"
    >
      {[
        { id: 'chart', label: 'Chart' },
        { id: 'table', label: 'Table' },
      ].map((option) => {
        const active = view === option.id
        return (
          <button
            key={option.id}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.id)}
            className={`focus-ring rounded-md px-3 py-1 text-xs font-medium transition ${
              active
                ? 'bg-white text-indigo-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-800'
            }`}
          >
            {option.label}
          </button>
        )
      })}
    </div>
  )
}

const EMPTY_ARRAY = []

export default function ChartView({ chart, result, title = 'Query results' }) {
  const columns = Array.isArray(result?.columns) ? result.columns : EMPTY_ARRAY
  const rows = Array.isArray(result?.rows) ? result.rows : EMPTY_ARRAY
  const model = useMemo(() => buildChartModel(chart, columns, rows), [chart, columns, rows])
  const [viewChoice, setViewChoice] = useState(null)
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
          <p className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-600">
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

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Visualization
        </p>
        <ViewToggle view={view} onChange={setViewChoice} />
      </div>

      {view === 'chart' && (
        <figure className="rounded-xl border border-slate-200 bg-white p-3 sm:p-4">
          <figcaption className="mb-2 text-sm font-medium text-slate-800">
            {model.title || title}
          </figcaption>
          <div role="img" aria-label={describeChart(model)} className="w-full">
            {model.type === 'line' ? (
              <LineChart
                responsive
                accessibilityLayer
                style={{ width: '100%', height: 300 }}
                data={model.points}
                margin={{ top: 8, right: 16, bottom: 24, left: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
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
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  formatter={tooltipFormatter}
                  labelFormatter={formatCategoryLabel}
                />
                {showLegend && <Legend wrapperStyle={LEGEND_STYLE} formatter={humanizeField} />}
                {model.series.map((series) => (
                  <Line
                    key={series.key}
                    type="monotone"
                    dataKey={series.key}
                    name={series.key}
                    stroke={series.color}
                    strokeWidth={2}
                    dot={
                      model.points.length <= 12
                        ? { r: 2.5, strokeWidth: 0, fill: series.color }
                        : false
                    }
                    activeDot={{ r: 4 }}
                  />
                ))}
              </LineChart>
            ) : (
              <BarChart
                responsive
                accessibilityLayer
                style={{ width: '100%', height: 320 }}
                data={model.points}
                margin={{ top: 8, right: 16, bottom: 24, left: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" vertical={false} />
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
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  formatter={tooltipFormatter}
                  labelFormatter={formatCategoryLabel}
                />
                {showLegend && <Legend wrapperStyle={LEGEND_STYLE} formatter={humanizeField} />}
                {model.series.map((series) => (
                  <Bar
                    key={series.key}
                    dataKey={series.key}
                    name={series.key}
                    fill={series.color}
                    radius={[4, 4, 0, 0]}
                    maxBarSize={48}
                  />
                ))}
              </BarChart>
            )}
          </div>
          {model.pointsTruncated && (
            <p className="mt-2 text-xs text-slate-500">
              Showing the first {MAX_CHART_POINTS} of {model.totalPoints} points.
            </p>
          )}
        </figure>
      )}

      {table}
    </div>
  )
}
