import { humanizeField } from './format'

export const MAX_CHART_POINTS = 50

// Okabe-Ito color-blind safe palette (plus a dark neutral for extra series).
export const CHART_COLORS = [
  '#0072B2',
  '#E69F00',
  '#009E73',
  '#CC79A7',
  '#D55E00',
  '#56B4E9',
  '#4D4D4D',
]

function isPlainObject(value) {
  return value !== null && typeof value === 'object' && !Array.isArray(value)
}

function toChartNumber(value) {
  if (value === null || value === undefined || value === '') return null
  if (typeof value === 'number') return Number.isFinite(value) ? value : null
  if (typeof value === 'string') {
    const parsed = Number(value)
    return Number.isFinite(parsed) ? parsed : null
  }
  return null
}

/**
 * Validate the backend visualization config against the real result columns and
 * build a render-ready model. Never throws.
 *
 * Returns `{ ok: true, ... }` or `{ ok: false, reason, warn }`.
 */
export function buildChartModel(chart, columns = [], rows = []) {
  if (!chart || typeof chart !== 'object') {
    return { ok: false, reason: 'No visualization config was returned.', warn: false }
  }

  const chartType = chart.chart_type
  if (chartType !== 'line' && chartType !== 'bar') {
    return { ok: false, reason: `chart_type "${String(chartType)}" is rendered as a table.`, warn: false }
  }

  const columnNames = new Set(
    (Array.isArray(columns) ? columns : [])
      .map((column) => column?.name)
      .filter((name) => typeof name === 'string'),
  )

  const xField = typeof chart.x_field === 'string' ? chart.x_field : ''
  if (!xField) {
    return { ok: false, reason: 'The chart config has no x_field.', warn: true }
  }
  if (!columnNames.has(xField)) {
    return {
      ok: false,
      reason: `The chart x_field "${xField}" is not in the result columns.`,
      warn: true,
    }
  }

  const yFields = (Array.isArray(chart.y_fields) ? chart.y_fields : []).filter(
    (field) => typeof field === 'string' && field.length > 0,
  )
  if (yFields.length === 0) {
    return { ok: false, reason: 'The chart config has no y_fields.', warn: true }
  }
  const missingY = yFields.filter((field) => !columnNames.has(field))
  if (missingY.length > 0) {
    return {
      ok: false,
      reason: `The chart y_fields ${missingY.map((field) => `"${field}"`).join(', ')} are not in the result columns.`,
      warn: true,
    }
  }

  const configuredSeries = Array.isArray(chart.series) ? chart.series.filter(isPlainObject) : []
  const sourcePoints = configuredSeries.length > 0 ? configuredSeries : Array.isArray(rows) ? rows : []

  const cleaned = []
  for (const point of sourcePoints) {
    if (!isPlainObject(point)) continue
    const xValue = point[xField]
    if (xValue === null || xValue === undefined) continue
    const next = { [xField]: xValue }
    let hasNumber = false
    for (const field of yFields) {
      const numeric = toChartNumber(point[field])
      next[field] = numeric
      if (numeric !== null) hasNumber = true
    }
    if (hasNumber) cleaned.push(next)
  }

  if (cleaned.length === 0) {
    return { ok: false, reason: 'The chart has no plottable data points.', warn: true }
  }

  const totalPoints = cleaned.length
  const points = cleaned.slice(0, MAX_CHART_POINTS)

  return {
    ok: true,
    type: chartType,
    title: typeof chart.title === 'string' && chart.title.trim() ? chart.title.trim() : '',
    xField,
    yFields,
    points,
    totalPoints,
    pointsTruncated: totalPoints > MAX_CHART_POINTS,
    series: yFields.map((key, index) => ({
      key,
      name: humanizeField(key),
      color: CHART_COLORS[index % CHART_COLORS.length],
    })),
  }
}

export function describeChart(model) {
  if (!model?.ok) return 'Chart unavailable'
  const kind = model.type === 'line' ? 'Line chart' : 'Bar chart'
  const title = model.title ? ` titled "${model.title}"` : ''
  const pointsLabel = model.points.length === 1 ? '1 data point' : `${model.points.length} data points`
  const xLabel = humanizeField(model.xField)
  const yLabel = model.yFields.map(humanizeField).join(', ')
  return `${kind}${title} with ${pointsLabel}. X axis: ${xLabel}. Y axis: ${yLabel}.`
}
