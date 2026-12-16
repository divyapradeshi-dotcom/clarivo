import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import ResultView from './ResultView'

const columns = [
  { name: 'total_revenue', data_type: 'numeric' },
]
const rows = [{ total_revenue: 13591643.7 }]

function makeMessage(overrides = {}) {
  return {
    id: 'm1',
    role: 'assistant',
    kind: 'result',
    content: 'Total revenue was 13,591,643.70.',
    summary: 'Total revenue was 13,591,643.70.',
    assumptions: ['All-time data was used.'],
    sql: 'SELECT SUM(payment_value) AS total_revenue FROM order_payments',
    result: { columns, rows, row_count: 1, truncated: false },
    chart: null,
    fromHistory: false,
    ...overrides,
  }
}

function isBefore(nodeA, nodeB) {
  return Boolean(nodeA.compareDocumentPosition(nodeB) & Node.DOCUMENT_POSITION_FOLLOWING)
}

describe('ResultView', () => {
  it('composes summary, assumptions, KPI card, table and SQL panel in order', () => {
    const message = makeMessage({
      chart: {
        chart_type: 'kpi',
        title: 'Total revenue',
        x_field: null,
        y_fields: ['total_revenue'],
        series: [],
        kpi: { label: 'Total Revenue', value: 13591643.7, unit: 'currency' },
      },
    })

    render(<ResultView message={message} />)

    const summary = screen.getByText('Total revenue was 13,591,643.70.')
    const assumptions = screen.getByText(/Assumptions & defaults applied/)
    const assumptionItem = screen.getByText('All-time data was used.')
    const kpiLabel = screen.getByText('Total Revenue')
    const kpiValue = screen.getByTitle('13591643.7')
    const table = screen.getByRole('table')
    const sqlButton = screen.getByRole('button', { name: 'Show generated SQL' })

    expect(kpiValue).toHaveTextContent('13,591,643.70')
    expect(isBefore(summary, assumptions)).toBe(true)
    expect(isBefore(assumptions, assumptionItem)).toBe(true)
    expect(isBefore(assumptionItem, kpiLabel)).toBe(true)
    expect(isBefore(kpiLabel, kpiValue)).toBe(true)
    expect(isBefore(kpiValue, table)).toBe(true)
    expect(isBefore(table, sqlButton)).toBe(true)

    // SqlPanel is rendered once, inside ResultView.
    expect(screen.getAllByRole('button', { name: 'Show generated SQL' })).toHaveLength(1)
    expect(screen.queryByText('SQL')).not.toBeInTheDocument()
  })

  it('renders several KPI values in a responsive grid', () => {
    const message = makeMessage({
      result: {
        columns: [
          { name: 'total_revenue', data_type: 'numeric' },
          { name: 'order_count', data_type: 'numeric' },
        ],
        rows: [{ total_revenue: 100, order_count: 5 }],
        row_count: 1,
        truncated: false,
      },
      chart: {
        chart_type: 'kpi',
        title: 'KPIs',
        x_field: null,
        y_fields: [],
        series: [],
        kpi: null,
        kpis: [
          { label: 'Revenue', value: 13591643.7, unit: 'currency' },
          { label: 'Conversion', value: 4.5, unit: '%' },
          { label: 'Orders', value: 1200, unit: 'count' },
        ],
      },
    })

    const { container } = render(<ResultView message={message} />)

    expect(screen.getByText('Revenue')).toBeInTheDocument()
    expect(screen.getByText('13,591,643.70')).toBeInTheDocument()
    expect(screen.getByText('4.5%')).toBeInTheDocument()
    expect(screen.getByText('1,200')).toBeInTheDocument()
    const grid = container.querySelector('.grid')
    expect(grid).not.toBeNull()
    expect(grid.className).toContain('sm:grid-cols-2')
  })

  it('renders a chart view for line/bar results and handles a missing chart field', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    try {
      const message = makeMessage({
        result: {
          columns: [
            { name: 'month', data_type: 'text' },
            { name: 'revenue', data_type: 'numeric' },
          ],
          rows: [
            { month: '2017-10', revenue: 100 },
            { month: '2017-11', revenue: 200 },
          ],
          row_count: 2,
          truncated: false,
        },
        chart: {
          chart_type: 'line',
          title: 'Revenue by month',
          x_field: 'month',
          y_fields: ['revenue', 'missing_column'],
          series: [],
          kpi: null,
        },
      })

      render(<ResultView message={message} />)

      expect(screen.getByRole('button', { name: 'Show generated SQL' })).toBeInTheDocument()
      expect(screen.getByRole('table')).toBeInTheDocument()
      expect(screen.queryByRole('figure')).not.toBeInTheDocument()
      expect(warn).toHaveBeenCalled()
    } finally {
      warn.mockRestore()
    }
  })

  it('shows an empty state without crashing when the result has no rows', () => {
    render(
      <ResultView
        message={makeMessage({
          result: { columns: [{ name: 'total_revenue', data_type: 'numeric' }], rows: [], row_count: 0, truncated: false },
          chart: { chart_type: 'table', title: 'Empty', x_field: null, y_fields: [], series: [], kpi: null },
        })}
      />,
    )

    expect(screen.getByText('No rows matched your question.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Show generated SQL' })).toBeInTheDocument()
  })

  it('handles a message with no result payload at all', () => {
    render(
      <ResultView
        message={makeMessage({
          result: null,
          chart: null,
          assumptions: [],
          sql: null,
        })}
      />,
    )

    expect(screen.getByText('No rows matched your question.')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Show generated SQL' })).not.toBeInTheDocument()
  })

  it('notes when a result was rebuilt from saved history', () => {
    render(
      <ResultView
        message={makeMessage({
          fromHistory: true,
          chart: null,
        })}
      />,
    )

    expect(screen.getByText(/rebuilt from saved history/)).toBeInTheDocument()
  })
})
