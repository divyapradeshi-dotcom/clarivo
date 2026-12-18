const NULL_DISPLAY = '—'
const LOCALE = 'en-US'

interface NumberFormatOptions {
  minimumFractionDigits?: number
  maximumFractionDigits?: number
  notation?: 'standard' | 'compact'
}

interface CurrencyFormatOptions {
  compact?: boolean
  minimumFractionDigits?: number
  maximumFractionDigits?: number
}

interface PercentFormatOptions {
  signed?: boolean
  minimumFractionDigits?: number
  maximumFractionDigits?: number
}

function isFiniteNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value)
}

export function formatNumber(
  value: number | null | undefined,
  {
    minimumFractionDigits = 0,
    maximumFractionDigits = 2,
    notation = 'standard',
  }: NumberFormatOptions = {},
): string {
  if (!isFiniteNumber(value)) return NULL_DISPLAY

  return new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits,
    maximumFractionDigits,
    notation,
  }).format(value)
}

export function formatCurrency(
  value: number | null | undefined,
  {
    compact = false,
    minimumFractionDigits,
    maximumFractionDigits,
  }: CurrencyFormatOptions = {},
): string {
  if (!isFiniteNumber(value)) return NULL_DISPLAY

  return new Intl.NumberFormat(LOCALE, {
    style: 'currency',
    currency: 'USD',
    notation: compact ? 'compact' : 'standard',
    minimumFractionDigits: compact ? 0 : (minimumFractionDigits ?? 2),
    maximumFractionDigits: compact ? (maximumFractionDigits ?? 1) : (maximumFractionDigits ?? 2),
  }).format(value)
}

/**
 * Formats a percentage value expressed in percentage points
 * (for example, 4.8 -> "4.8%", 12.5 -> "+12.5%" when signed).
 */
export function formatPercent(
  value: number | null | undefined,
  {
    signed = false,
    minimumFractionDigits = 0,
    maximumFractionDigits = 1,
  }: PercentFormatOptions = {},
): string {
  if (!isFiniteNumber(value)) return NULL_DISPLAY

  const formatted = new Intl.NumberFormat(LOCALE, {
    minimumFractionDigits,
    maximumFractionDigits,
    signDisplay: signed ? 'exceptZero' : 'auto',
  }).format(value)

  return `${formatted}%`
}

function parseDate(value: string | number | Date): Date | null {
  if (value instanceof Date) {
    return Number.isNaN(value.getTime()) ? null : value
  }

  if (typeof value === 'number') {
    const date = new Date(value)
    return Number.isNaN(date.getTime()) ? null : date
  }

  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (!trimmed) return null

    // Parse date-only strings as local dates so they don't shift by timezone.
    const dateOnly = trimmed.match(/^(\d{4})-(\d{2})-(\d{2})$/)
    if (dateOnly) {
      const [, year, month, day] = dateOnly
      const date = new Date(Number(year), Number(month) - 1, Number(day))
      return Number.isNaN(date.getTime()) ? null : date
    }

    const date = new Date(trimmed)
    return Number.isNaN(date.getTime()) ? null : date
  }

  return null
}

export function formatDate(
  value: string | number | Date | null | undefined,
  options: Intl.DateTimeFormatOptions = { month: 'short', day: 'numeric', year: 'numeric' },
): string {
  if (value === null || value === undefined) return NULL_DISPLAY
  const date = parseDate(value)
  if (!date) return NULL_DISPLAY
  return new Intl.DateTimeFormat(LOCALE, options).format(date)
}

export function formatDuration(milliseconds: number | null | undefined): string {
  if (!isFiniteNumber(milliseconds)) return NULL_DISPLAY
  const seconds = Math.max(0, milliseconds) / 1000
  return `${formatNumber(seconds, { minimumFractionDigits: 1, maximumFractionDigits: 1 })}s`
}

const ISO_DATE_ONLY_RE = /^\d{4}-\d{2}-\d{2}$/
const ISO_DATE_TIME_RE = /^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}/

const CURRENCY_COLUMN_HINTS = [
  'revenue',
  'amount',
  'price',
  'freight',
  'sales',
  'cost',
  'value',
  'paid',
  'payment',
]
const NON_CURRENCY_COLUMN_HINTS = [
  'count',
  'number',
  'num',
  'qty',
  'quantity',
  'installment',
  'score',
  'rating',
  'id',
]
const PERCENT_COLUMN_HINTS = ['percent', 'percentage', 'pct', 'rate', 'ratio', 'margin']

function columnTokens(name: string): string[] {
  return name
    .replace(/([a-z0-9])([A-Z])/g, '$1 $2')
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter(Boolean)
}

function hasTokenHint(tokens: string[], hints: string[]): boolean {
  return tokens.some(
    (token) =>
      hints.includes(token) ||
      (token.length > 2 && token.endsWith('s') && hints.includes(token.slice(0, -1))),
  )
}

export function formatColumnLabel(name: string): string {
  const label = name.replace(/[_-]+/g, ' ').trim()
  if (!label) return name
  return label.replace(/\b\w/g, (letter) => letter.toUpperCase())
}

export function isCurrencyColumn(name: string | null | undefined): boolean {
  if (!name) return false
  const tokens = columnTokens(name)
  if (hasTokenHint(tokens, NON_CURRENCY_COLUMN_HINTS)) return false
  return hasTokenHint(tokens, CURRENCY_COLUMN_HINTS)
}

function isPercentColumn(name: string | null | undefined): boolean {
  if (!name) return false
  return hasTokenHint(columnTokens(name), PERCENT_COLUMN_HINTS)
}

/**
 * Formats a value returned by the Ask AI endpoint for display in tables and charts.
 * Numbers and date/datetime strings are formatted through the shared formatters.
 */
export function formatResultValue(value: unknown, columnName?: string): string {
  if (value === null || value === undefined) return NULL_DISPLAY
  if (typeof value === 'number') {
    if (!isFiniteNumber(value)) return NULL_DISPLAY
    if (isCurrencyColumn(columnName)) return formatCurrency(value)
    if (isPercentColumn(columnName)) return formatPercent(value)
    return formatNumber(value)
  }
  if (typeof value === 'boolean') return value ? 'Yes' : 'No'
  if (typeof value === 'string') {
    const trimmed = value.trim()
    if (!trimmed) return NULL_DISPLAY
    if (ISO_DATE_ONLY_RE.test(trimmed)) return formatDate(trimmed)
    if (ISO_DATE_TIME_RE.test(trimmed)) {
      return formatDate(trimmed, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: 'numeric',
        minute: '2-digit',
      })
    }
    return value
  }
  return String(value)
}

export function toDateInputValue(value: string | number | Date): string {
  const date = parseDate(value)
  if (!date) return ''
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}
