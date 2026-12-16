import { describe, expect, it } from 'vitest'
import { buildChartModel, CHART_COLORS, describeChart, MAX_CHART_POINTS } from './chart'

const columns = [
  { name: 'category', data_type: 'text' },
  { name: 'total_sales', data_type: 'numeric' },
]

const barChart = {
  chart_type: 'bar',
  title: 'Sales by category',
  x_field: 'category',
  y_fields: ['total_sales'],
  series: [
    { category: 'books', total_sales: 120 },
    { category: 'toys', total_sales: 80 },
  ],
  kpi: null,
}

describe('buildChartModel', () => {
  it('builds a bar chart model from the backend visualization config', () => {
    const model = buildChartModel(barChart, columns, [])
    expect(model.ok).toBe(true)
    expect(model.type).toBe('bar')
    expect(model.xField).toBe('category')
    expect(model.yFields).toEqual(['total_sales'])
    expect(model.points).toEqual([
      { category: 'books', total_sales: 120 },
      { category: 'toys', total_sales: 80 },
    ])
    expect(model.series).toEqual([
      { key: 'total_sales', name: 'Total Sales', color: CHART_COLORS[0] },
    ])
    expect(model.pointsTruncated).toBe(false)
  })

  it('supports line charts with multiple y fields', () => {
    const lineChart = {
      chart_type: 'line',
      title: 'Revenue over time',
      x_field: 'month',
      y_fields: ['revenue', 'orders'],
      series: [{ month: '2017-01', revenue: 10, orders: 2 }],
    }
    const model = buildChartModel(
      lineChart,
      [
        { name: 'month', data_type: 'text' },
        { name: 'revenue', data_type: 'numeric' },
        { name: 'orders', data_type: 'numeric' },
      ],
      [],
    )
    expect(model.ok).toBe(true)
    expect(model.type).toBe('line')
    expect(model.series).toHaveLength(2)
    expect(model.series[1].color).toBe(CHART_COLORS[1])
    expect(describeChart(model)).toBe(
      'Line chart titled "Revenue over time" with 1 data point. X axis: Month. Y axis: Revenue, Orders.',
    )
  })

  it('falls back with a warning when a referenced field is missing from columns', () => {
    const model = buildChartModel(
      { ...barChart, y_fields: ['total_sales', 'does_not_exist'] },
      columns,
      [],
    )
    expect(model.ok).toBe(false)
    expect(model.warn).toBe(true)
    expect(model.reason).toMatch(/does_not_exist/)

    const missingX = buildChartModel({ ...barChart, x_field: 'nope' }, columns, [])
    expect(missingX.ok).toBe(false)
    expect(missingX.warn).toBe(true)
    expect(missingX.reason).toMatch(/nope/)
  })

  it('does not warn for table or unknown chart types', () => {
    const tableModel = buildChartModel({ chart_type: 'table', title: 'Rows' }, columns, [])
    expect(tableModel.ok).toBe(false)
    expect(tableModel.warn).toBe(false)

    const unknownModel = buildChartModel({ chart_type: 'pie', title: '???' }, columns, [])
    expect(unknownModel.ok).toBe(false)
    expect(unknownModel.warn).toBe(false)
  })

  it('caps chart points at 50 and notes truncation', () => {
    const series = Array.from({ length: 65 }, (_, index) => ({
      category: `c${index}`,
      total_sales: index,
    }))
    const model = buildChartModel({ ...barChart, series }, columns, [])
    expect(model.ok).toBe(true)
    expect(model.points).toHaveLength(MAX_CHART_POINTS)
    expect(model.totalPoints).toBe(65)
    expect(model.pointsTruncated).toBe(true)
  })

  it('falls back to rows when series is empty and drops unplottable rows', () => {
    const rows = [
      { category: 'books', total_sales: 120 },
      { category: null, total_sales: 50 },
      { category: 'toys', total_sales: null },
    ]
    const model = buildChartModel({ ...barChart, series: [] }, columns, rows)
    expect(model.ok).toBe(true)
    expect(model.points).toEqual([{ category: 'books', total_sales: 120 }])
  })

  it('rejects charts with no plottable points or no config', () => {
    expect(buildChartModel(null, columns, []).ok).toBe(false)
    expect(buildChartModel(null, columns, []).warn).toBe(false)

    const emptyModel = buildChartModel({ ...barChart, series: [] }, columns, [])
    expect(emptyModel.ok).toBe(false)
    expect(emptyModel.warn).toBe(true)
  })
})
