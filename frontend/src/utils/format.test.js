import { describe, expect, it } from 'vitest'
import {
  buildCsvFilename,
  compareValues,
  csvCell,
  formatAxisNumber,
  formatCellValue,
  formatDateValue,
  formatKpiValue,
  formatNumber,
  humanizeField,
  inferUnitFromColumnName,
  isMoneyColumnName,
  rowsToCsv,
  sortRows,
  truncateLabel,
} from './format'

describe('number and money formatting', () => {
  it('adds thousands separators and keeps at most 2 decimals', () => {
    expect(formatNumber(1234567.891)).toBe('1,234,567.89')
    expect(formatNumber(1000)).toBe('1,000')
    expect(formatNumber(0)).toBe('0')
    expect(formatNumber(null)).toBe('—')
    expect(formatNumber(Number.NaN)).toBe('—')
  })

  it('detects money column names', () => {
    expect(isMoneyColumnName('total_revenue')).toBe(true)
    expect(isMoneyColumnName('price')).toBe(true)
    expect(isMoneyColumnName('avg_order_amount')).toBe(true)
    expect(isMoneyColumnName('total_orders')).toBe(false)
    expect(isMoneyColumnName('order_count')).toBe(false)
    expect(isMoneyColumnName('customer_state')).toBe(false)
    expect(isMoneyColumnName('payment_installments')).toBe(false)
  })

  it('formats table values without changing the underlying data', () => {
    const moneyColumn = { name: 'total_revenue', data_type: 'numeric' }
    const countColumn = { name: 'order_count', data_type: 'numeric' }
    const textColumn = { name: 'customer_state', data_type: 'text' }

    expect(formatCellValue(13591643.7, moneyColumn)).toBe('13,591,643.70')
    expect(formatCellValue(1234.5, countColumn)).toBe('1,234.5')
    expect(formatCellValue(1200, countColumn)).toBe('1,200')
    expect(formatCellValue(null, countColumn)).toBe('—')
    expect(formatCellValue(undefined, textColumn)).toBe('—')
    expect(formatCellValue(true, { name: 'flag', data_type: 'boolean' })).toBe('true')
    expect(formatCellValue('SP', textColumn)).toBe('SP')
    expect(formatCellValue({ a: 1 }, { name: 'payload', data_type: 'json' })).toBe('{"a":1}')
  })

  it('formats dates in a readable way and falls back to the raw string', () => {
    expect(formatDateValue('2017-11-15')).toBe('Nov 15, 2017')
    expect(formatDateValue('2017-11')).toBe('Nov 2017')
    expect(formatDateValue('2017-11-15T00:00:00')).toBe('Nov 15, 2017')
    expect(formatDateValue('2017-11-15T14:30:00')).toBe('Nov 15, 2017, 14:30')
    expect(formatDateValue('2017-11-15T00:00:00Z')).toBe('Nov 15, 2017')
    expect(formatDateValue('not-a-date')).toBe('not-a-date')
    expect(formatCellValue('2017-11-15', { name: 'order_date', data_type: 'date' })).toBe(
      'Nov 15, 2017',
    )
    expect(formatCellValue('2017-11', { name: 'month', data_type: 'text' })).toBe('Nov 2017')
    expect(formatCellValue('SP', { name: 'customer_state', data_type: 'text' })).toBe('SP')
  })

  it('formats KPI values for currency, percent and counts', () => {
    expect(formatKpiValue(13591643.7, 'currency')).toMatchObject({
      display: '13,591,643.70',
      exact: '13591643.7',
      unitLabel: 'currency',
    })
    expect(formatKpiValue(12.5, '%')).toMatchObject({ display: '12.5%', unitLabel: '' })
    expect(formatKpiValue(1234, null)).toMatchObject({ display: '1,234', unitLabel: '' })
    expect(formatKpiValue(1234, 'count')).toMatchObject({
      display: '1,234',
      unitLabel: 'count',
    })
    expect(formatKpiValue(null, 'currency')).toMatchObject({ display: '—', exact: '' })
  })

  it('infers units from column names for rebuilt history KPIs', () => {
    expect(inferUnitFromColumnName('total_revenue')).toBe('currency')
    expect(inferUnitFromColumnName('conversion_rate')).toBe('%')
    expect(inferUnitFromColumnName('order_count')).toBe(null)
    expect(humanizeField('total_revenue')).toBe('Total Revenue')
    expect(truncateLabel('A very long category label', 12)).toBe('A very long…')
    expect(formatAxisNumber(13591643.7)).toBe('13.6M')
    expect(formatAxisNumber(950)).toBe('950')
  })
})

describe('sorting', () => {
  it('compares numbers, strings and blanks', () => {
    expect(compareValues(2, 10)).toBeLessThan(0)
    expect(compareValues('item 2', 'item 10')).toBeLessThan(0)
    expect(compareValues(null, 1)).toBeGreaterThan(0)
  })

  it('sorts rows without mutating the input and always puts nulls last', () => {
    const rows = [
      { name: 'b', value: 2 },
      { name: 'a', value: null },
      { name: 'c', value: 10 },
    ]

    expect(sortRows(rows, 'value', 'asc').map((row) => row.name)).toEqual(['b', 'c', 'a'])
    expect(sortRows(rows, 'value', 'desc').map((row) => row.name)).toEqual(['c', 'b', 'a'])
    expect(sortRows(rows, 'name', 'asc').map((row) => row.name)).toEqual(['a', 'b', 'c'])
    expect(rows.map((row) => row.name)).toEqual(['b', 'a', 'c'])
  })
})

describe('CSV export', () => {
  it('escapes commas, quotes and newlines', () => {
    expect(csvCell('Smith, John')).toBe('"Smith, John"')
    expect(csvCell('He said "hi"')).toBe('"He said ""hi"""')
    expect(csvCell('line one\nline two')).toBe('"line one\nline two"')
    expect(csvCell(null)).toBe('')
    expect(csvCell(false)).toBe('false')
    expect(csvCell(12.5)).toBe('12.5')
  })

  it('protects against spreadsheet formula injection in string cells', () => {
    expect(csvCell('=SUM(A1:A10)')).toBe("'=SUM(A1:A10)")
    expect(csvCell('+1+1')).toBe("'+1+1")
    expect(csvCell('-2+3')).toBe("'-2+3")
    expect(csvCell('@SUM(A1)')).toBe("'@SUM(A1)")
    expect(csvCell('=HYPERLINK("http://x","y")')).toBe('"\'=HYPERLINK(""http://x"",""y"")"')
    // Real negative numbers stay numeric so Excel reads them as numbers.
    expect(csvCell(-5)).toBe('-5')
  })

  it('builds a CSV with header and rows in column order', () => {
    const columns = [
      { name: 'state', data_type: 'text' },
      { name: 'revenue', data_type: 'numeric' },
    ]
    const rows = [
      { state: 'SP', revenue: 1000 },
      { state: ',RJ', revenue: null },
    ]
    expect(rowsToCsv(columns, rows)).toBe('state,revenue\r\nSP,1000\r\n",RJ",')
  })

  it('builds safe CSV filenames', () => {
    expect(buildCsvFilename('Revenue by product category for last quarter')).toBe(
      'revenue-by-product-category-for-last-quarter.csv',
    )
    expect(buildCsvFilename('???')).toBe('clarivo-results.csv')
    expect(buildCsvFilename('')).toBe('clarivo-results.csv')
  })
})
