export const NULL_DISPLAY = '—'

const MONEY_HINTS = [
  'revenue',
  'total',
  'price',
  'cost',
  'profit',
  'amount',
  'sales',
  'payment',
  'freight',
  'spend',
  'income',
  'gmv',
]

const NON_MONEY_TOKENS = new Set([
  'count',
  'counts',
  'qty',
  'quantity',
  'num',
  'number',
  'percent',
  'pct',
  'percentage',
  'rate',
  'ratio',
  'installments',
  'orders',
  'items',
  'users',
  'customers',
  'products',
  'sellers',
  'reviews',
  'days',
  'weeks',
  'months',
  'years',
  'id',
  'ids',
])

const DATE_NAME_HINTS = ['date', 'time', 'timestamp', 'month', 'day', 'week', 'year', 'period', 'quarter']

const ISO_MONTH_RE = /^\d{4}-\d{2}$/
const ISO_DATE_RE = /^(\d{4})-(\d{2})-(\d{2})$/
const ISO_DATETIME_RE =
  /^(\d{4})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::\d{2})?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?$/
const TIME_ONLY_RE = /^\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?$/

const numberFormatterCache = new Map()

function getNumberFormatter(minimumFractionDigits, maximumFractionDigits) {
  const key = `${minimumFractionDigits}:${maximumFractionDigits}`
  let formatter = numberFormatterCache.get(key)
  if (!formatter) {
    formatter = new Intl.NumberFormat('en-US', {
      minimumFractionDigits,
      maximumFractionDigits,
    })
    numberFormatterCache.set(key, formatter)
  }
  return formatter
}

export function formatNumber(value, { minimumFractionDigits = 0, maximumFractionDigits = 2 } = {}) {
  if (typeof value !== 'number' || !Number.isFinite(value)) return NULL_DISPLAY
  return getNumberFormatter(minimumFractionDigits, maximumFractionDigits).format(value)
}

export function humanizeField(name) {
  const text = String(name ?? '')
    .replace(/[_-]+/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
  if (!text) return ''
  return text.replace(/\b\w/g, (character) => character.toUpperCase())
}

function columnTokens(name) {
  return String(name ?? '')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean)
}

export function isMoneyColumnName(name) {
  const lowered = String(name ?? '').toLowerCase()
  const tokens = columnTokens(name)
  if (tokens.some((token) => NON_MONEY_TOKENS.has(token))) return false
  return MONEY_HINTS.some((hint) => lowered.includes(hint))
}

export function inferUnitFromColumnName(name) {
  const lowered = String(name ?? '').toLowerCase()
  if (['percent', 'pct', 'rate', 'ratio'].some((token) => lowered.includes(token))) return '%'
  if (
    ['revenue', 'sales', 'amount', 'price', 'cost', 'payment', 'total_value', 'profit'].some(
      (token) => lowered.includes(token),
    )
  ) {
    return 'currency'
  }
  return null
}

export function isNumericColumn(column) {
  return column?.data_type === 'numeric'
}

export function isDateColumn(column) {
  const dataType = column?.data_type
  return dataType === 'date' || dataType === 'datetime' || dataType === 'time'
}

export function looksLikeIsoDate(value) {
  if (typeof value !== 'string') return false
  const trimmed = value.trim()
  return (
    ISO_MONTH_RE.test(trimmed) ||
    ISO_DATE_RE.test(trimmed) ||
    ISO_DATETIME_RE.test(trimmed) ||
    TIME_ONLY_RE.test(trimmed)
  )
}

function isDateLikeTextColumn(column, value) {
  if (column?.data_type !== 'text') return false
  const lowered = String(column?.name ?? '').toLowerCase()
  if (!DATE_NAME_HINTS.some((hint) => lowered.includes(hint))) return false
  return looksLikeIsoDate(value)
}

const MONTH_NAMES = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
]

export function formatDateValue(value) {
  if (typeof value !== 'string') return value == null ? NULL_DISPLAY : String(value)
  const trimmed = value.trim()
  if (!trimmed) return trimmed

  const monthMatch = trimmed.match(ISO_MONTH_RE)
  if (monthMatch) {
    const [year, month] = trimmed.split('-').map(Number)
    if (month >= 1 && month <= 12) return `${MONTH_NAMES[month - 1]} ${year}`
    return trimmed
  }

  const dateMatch = trimmed.match(ISO_DATE_RE)
  if (dateMatch) {
    const [, year, month, day] = dateMatch
    const monthIndex = Number(month) - 1
    const dayNumber = Number(day)
    if (monthIndex >= 0 && monthIndex < 12 && dayNumber >= 1 && dayNumber <= 31) {
      return `${MONTH_NAMES[monthIndex]} ${dayNumber}, ${year}`
    }
    return trimmed
  }

  const dateTimeMatch = trimmed.match(ISO_DATETIME_RE)
  if (dateTimeMatch) {
    const [, year, month, day, hour, minute] = dateTimeMatch
    const monthIndex = Number(month) - 1
    const dayNumber = Number(day)
    if (monthIndex >= 0 && monthIndex < 12 && dayNumber >= 1 && dayNumber <= 31) {
      const datePart = `${MONTH_NAMES[monthIndex]} ${dayNumber}, ${year}`
      if (hour === '00' && minute === '00') return datePart
      return `${datePart}, ${hour}:${minute}`
    }
    return trimmed
  }

  if (TIME_ONLY_RE.test(trimmed)) {
    return trimmed.slice(0, 5)
  }

  return trimmed
}

function stringifyObject(value) {
  if (value === null || value === undefined) return NULL_DISPLAY
  try {
    return JSON.stringify(value)
  } catch {
    return String(value)
  }
}

/**
 * Turn a raw result cell into its display text. Never changes the underlying data.
 */
export function formatCellValue(value, column = null) {
  if (value === null || value === undefined) return NULL_DISPLAY
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (typeof value === 'object') return stringifyObject(value)

  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return NULL_DISPLAY
    if (isMoneyColumnName(column?.name)) {
      return formatNumber(value, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    }
    return formatNumber(value, { minimumFractionDigits: 0, maximumFractionDigits: 2 })
  }

  if (isDateColumn(column) || isDateLikeTextColumn(column, value)) {
    return formatDateValue(String(value))
  }

  return String(value)
}

export function formatKpiValue(value, unit) {
  if (value === null || value === undefined || typeof value !== 'number' || !Number.isFinite(value)) {
    return { display: NULL_DISPLAY, exact: '', unitLabel: '' }
  }

  const exact = String(value)
  const normalizedUnit = typeof unit === 'string' ? unit.trim().toLowerCase() : ''

  if (['%', 'percent', 'percentage', 'pct'].includes(normalizedUnit)) {
    return {
      display: `${formatNumber(value, { minimumFractionDigits: 0, maximumFractionDigits: 2 })}%`,
      exact,
      unitLabel: '',
    }
  }

  if (normalizedUnit === 'currency') {
    return {
      display: formatNumber(value, { minimumFractionDigits: 2, maximumFractionDigits: 2 }),
      exact,
      unitLabel: 'currency',
    }
  }

  const isInteger = Number.isInteger(value)
  return {
    display: formatNumber(value, {
      minimumFractionDigits: 0,
      maximumFractionDigits: isInteger ? 0 : 2,
    }),
    exact,
    unitLabel: normalizedUnit,
  }
}

export function formatAxisNumber(value) {
  if (typeof value !== 'number' || !Number.isFinite(value)) {
    const coerced = Number(value)
    if (!Number.isFinite(coerced)) return ''
    value = coerced
  }
  if (Math.abs(value) >= 1000) {
    return new Intl.NumberFormat('en-US', {
      notation: 'compact',
      maximumFractionDigits: 1,
    }).format(value)
  }
  return formatNumber(value, { minimumFractionDigits: 0, maximumFractionDigits: 2 })
}

export function formatChartValue(value, columnName) {
  if (value === null || value === undefined) return NULL_DISPLAY
  if (typeof value === 'number' && Number.isFinite(value)) {
    if (isMoneyColumnName(columnName)) {
      return formatNumber(value, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    }
    return formatNumber(value, { minimumFractionDigits: 0, maximumFractionDigits: 2 })
  }
  return String(value)
}

export function truncateLabel(value, maxLength = 16) {
  const text = value === null || value === undefined ? NULL_DISPLAY : String(value)
  if (text.length <= maxLength) return text
  return `${text.slice(0, Math.max(1, maxLength - 1)).trimEnd()}…`
}

export function formatCategoryLabel(value) {
  if (value === null || value === undefined) return NULL_DISPLAY
  if (typeof value === 'boolean') return value ? 'true' : 'false'
  if (typeof value === 'number') return formatNumber(value, { maximumFractionDigits: 2 })
  if (looksLikeIsoDate(value) && !TIME_ONLY_RE.test(String(value).trim())) {
    return formatDateValue(String(value))
  }
  return String(value)
}

function isBlank(value) {
  return value === null || value === undefined
}

export function compareValues(a, b) {
  if (isBlank(a) && isBlank(b)) return 0
  if (isBlank(a)) return 1
  if (isBlank(b)) return -1
  if (typeof a === 'number' && typeof b === 'number') {
    return a === b ? 0 : a < b ? -1 : 1
  }
  if (typeof a === 'boolean' && typeof b === 'boolean') {
    return Number(a) - Number(b)
  }
  return String(a).localeCompare(String(b), undefined, { numeric: true, sensitivity: 'base' })
}

/**
 * Return a new array of rows sorted by `key`. Nulls always go last, regardless of direction.
 * Original order is kept for ties so sorting stays stable across renders.
 */
export function sortRows(rows, key, direction = 'asc') {
  if (!Array.isArray(rows)) return []
  const factor = direction === 'desc' ? -1 : 1
  return rows
    .map((row, index) => ({ row, index }))
    .sort((left, right) => {
      const leftValue = left.row?.[key]
      const rightValue = right.row?.[key]
      const leftBlank = isBlank(leftValue)
      const rightBlank = isBlank(rightValue)
      if (leftBlank && rightBlank) return left.index - right.index
      if (leftBlank) return 1
      if (rightBlank) return -1
      const result = compareValues(leftValue, rightValue)
      if (result === 0) return left.index - right.index
      return result * factor
    })
    .map((entry) => entry.row)
}

const FORMULA_PREFIXES = ['=', '+', '-', '@']

/**
 * Convert one raw value to an Excel-safe CSV cell.
 * Strings that could be interpreted as formulas are prefixed with a single quote.
 */
export function csvCell(value) {
  if (value === null || value === undefined) return ''
  let text
  if (typeof value === 'boolean') text = value ? 'true' : 'false'
  else if (typeof value === 'object') text = stringifyObject(value)
  else text = String(value)

  if (typeof value === 'string' && text.length > 0 && FORMULA_PREFIXES.includes(text[0])) {
    text = `'${text}`
  }

  if (/[",\r\n]/.test(text) || /^[ \t]|[ \t]$/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`
  }
  return text
}

export function rowsToCsv(columns, rows) {
  const safeColumns = Array.isArray(columns) ? columns : []
  const safeRows = Array.isArray(rows) ? rows : []
  const header = safeColumns.map((column) => csvCell(String(column?.name ?? ''))).join(',')
  const body = safeRows.map((row) =>
    safeColumns.map((column) => csvCell(row?.[column?.name])).join(','),
  )
  return [header, ...body].join('\r\n')
}

export function buildCsvFilename(title) {
  const base = String(title ?? '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 60)
    .replace(/-+$/g, '')
  return `${base || 'clarivo-results'}.csv`
}

export function downloadCsvFile(filename, csvContent) {
  const blob = new Blob([`\uFEFF${csvContent}`], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.style.display = 'none'
  document.body.appendChild(link)
  try {
    link.click()
  } finally {
    link.remove()
    URL.revokeObjectURL(url)
  }
}
