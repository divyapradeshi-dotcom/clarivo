import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ChartView from './ChartView'

const barColumns = [
  { name: 'product_category', data_type: 'text' },
  { name: 'total_sales', data_type: 'numeric' },
]

const barRows = [
  { product_category: 'health_beauty', total_sales: 1200 },
  { product_category: 'computers_accessories', total_sales: 800 },
]

const barChart = {
  chart_type: 'bar',
  title: 'Sales by product category',
  x_field: 'product_category',
  y_fields: ['total_sales'],
  series: barRows,
  kpi: null,
}

const lineColumns = [
  { name: 'month', data_type: 'text' },
  { name: 'revenue', data_type: 'numeric' },
  { name: 'orders', data_type: 'numeric' },
]

const lineChart = {
  chart_type: 'line',
  title: 'Revenue over time',
  x_field: 'month',
  y_fields: ['revenue', 'orders'],
  series: [
    { month: '2017-10', revenue: 1000, orders: 10 },
    { month: '2017-11', revenue: 1500, orders: 15 },
  ],
  kpi: null,
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ChartView', () => {
  it('shows the chart by default for bar results and toggles to the table and back', async () => {
    const user = userEvent.setup()
    render(
      <ChartView
        chart={barChart}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
        title="Sales by product category"
      />,
    )

    const chartButton = screen.getByRole('button', { name: 'Chart' })
    const tableButton = screen.getByRole('button', { name: 'Table' })
    expect(chartButton).toHaveAttribute('aria-pressed', 'true')
    expect(tableButton).toHaveAttribute('aria-pressed', 'false')

    const figure = screen.getByRole('figure')
    expect(figure).toBeInTheDocument()
    expect(screen.getByText('Sales by product category')).toBeInTheDocument()
    const chartImage = screen.getByRole('img', { name: /Bar chart titled "Sales by product category"/ })
    expect(chartImage).toBeInTheDocument()
    expect(screen.getByRole('table')).toBeInTheDocument()

    await user.click(tableButton)
    expect(tableButton).toHaveAttribute('aria-pressed', 'true')
    expect(screen.queryByRole('figure')).not.toBeInTheDocument()
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(within(screen.getByRole('table')).getByText('health_beauty')).toBeInTheDocument()

    await user.click(chartButton)
    expect(screen.getByRole('figure')).toBeInTheDocument()
  })

  it('shows a legend only when there is more than one series', () => {
    const { container, unmount } = render(
      <ChartView
        chart={lineChart}
        result={{
          columns: lineColumns,
          rows: lineChart.series,
          row_count: 2,
          truncated: false,
        }}
        title="Revenue over time"
      />,
    )

    expect(screen.getByRole('img', { name: /Line chart titled "Revenue over time"/ })).toBeInTheDocument()
    const multiLegend = container.querySelector('.recharts-legend-wrapper')
    expect(multiLegend).not.toBeNull()
    expect(multiLegend).toHaveTextContent('Revenue')
    expect(multiLegend).toHaveTextContent('Orders')
    unmount()

    const { container: singleContainer } = render(
      <ChartView
        chart={barChart}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
        title="Sales by product category"
      />,
    )

    expect(singleContainer.querySelector('.recharts-legend-wrapper')).toBeNull()
  })

  it('falls back to the table and logs a warning when a field is missing', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const chart = {
      ...barChart,
      y_fields: ['total_sales', 'missing_metric'],
    }

    render(
      <ChartView
        chart={chart}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
        title="Sales by product category"
      />,
    )

    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('figure')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Chart' })).not.toBeInTheDocument()
    expect(screen.getByText(/could not be drawn/)).toBeInTheDocument()
    expect(warn).toHaveBeenCalledTimes(1)
    expect(warn.mock.calls[0][0]).toMatch(/missing_metric/)
  })

  it('falls back without crashing when x_field is missing', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    render(
      <ChartView
        chart={{ ...barChart, x_field: 'not_a_column' }}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
      />,
    )

    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(warn).toHaveBeenCalledTimes(1)
    expect(warn.mock.calls[0][0]).toMatch(/not_a_column/)
  })

  it('renders the table only for table or unknown chart types', () => {
    const warn = vi.spyOn(console, 'warn').mockImplementation(() => {})
    const { rerender } = render(
      <ChartView
        chart={{ chart_type: 'table', title: 'Rows' }}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
        title="Rows"
      />,
    )

    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('figure')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Chart' })).not.toBeInTheDocument()

    rerender(
      <ChartView
        chart={{ chart_type: 'pie', title: 'Unknown' }}
        result={{ columns: barColumns, rows: barRows, row_count: 2, truncated: false }}
        title="Unknown"
      />,
    )
    expect(screen.getByRole('table')).toBeInTheDocument()
    expect(screen.queryByRole('figure')).not.toBeInTheDocument()
    expect(warn).not.toHaveBeenCalled()
  })

  it('caps chart points at 50 and notes the limit', () => {
    const series = Array.from({ length: 65 }, (_, index) => ({
      product_category: `category_${index}`,
      total_sales: index * 10,
    }))

    render(
      <ChartView
        chart={{ ...barChart, series }}
        result={{ columns: barColumns, rows: series, row_count: 65, truncated: false }}
        title="Many categories"
      />,
    )

    expect(screen.getByText('Showing the first 50 of 65 points.')).toBeInTheDocument()
  })
})
