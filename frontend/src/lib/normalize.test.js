import { describe, expect, it } from 'vitest'
import { historyToMessages, responseToAssistantMessage } from './normalize'

describe('responseToAssistantMessage', () => {
  it('keeps the backend chart config on live result messages', () => {
    const chart = {
      chart_type: 'kpi',
      title: 'Total revenue',
      x_field: null,
      y_fields: ['total_revenue'],
      series: [],
      kpi: { label: 'Total Revenue', value: 100, unit: 'currency' },
    }
    const message = responseToAssistantMessage({
      type: 'result',
      assistant_response: 'Total revenue was 100.',
      summary: 'Total revenue was 100.',
      assumptions: ['All-time data.'],
      sql: 'SELECT 100 AS total_revenue',
      result: {
        columns: [{ name: 'total_revenue', data_type: 'numeric' }],
        rows: [{ total_revenue: 100 }],
        row_count: 1,
        truncated: false,
      },
      chart,
    })

    expect(message.kind).toBe('result')
    expect(message.chart).toEqual(chart)
    expect(message.result.rows).toEqual([{ total_revenue: 100 }])
    expect(message.assumptions).toEqual(['All-time data.'])
  })

  it('normalizes a missing or malformed chart to null', () => {
    const base = {
      type: 'result',
      assistant_response: 'Done.',
      result: { columns: [], rows: [], row_count: 0, truncated: false },
    }
    expect(responseToAssistantMessage(base).chart).toBeNull()
    expect(responseToAssistantMessage({ ...base, chart: ['not', 'an', 'object'] }).chart).toBeNull()
  })
})

describe('historyToMessages', () => {
  it('rebuilds a KPI chart from saved single-row numeric previews', () => {
    const [message] = historyToMessages({
      state: 'COMPLETED',
      messages: [
        {
          id: 'm1',
          role: 'assistant',
          content: 'Total revenue was 100.',
          created_at: '2026-01-01T00:00:00Z',
          metadata: {
            sql: 'SELECT 100 AS total_revenue',
            result_preview: {
              columns: [{ name: 'total_revenue', data_type: 'numeric' }],
              sample_rows: [{ total_revenue: 100 }],
              row_count: 1,
              truncated: false,
              chart_type: 'kpi',
            },
          },
        },
      ],
    })

    expect(message.kind).toBe('result')
    expect(message.fromHistory).toBe(true)
    expect(message.chart).toMatchObject({
      chart_type: 'kpi',
      y_fields: ['total_revenue'],
      kpi: { label: 'Total Revenue', value: 100, unit: 'currency' },
    })
    expect(message.result.row_count).toBe(1)
  })

  it('falls back to the table for non-KPI history previews', () => {
    const [message] = historyToMessages({
      state: 'COMPLETED',
      messages: [
        {
          id: 'm2',
          role: 'assistant',
          content: 'Sales by category.',
          metadata: {
            result_preview: {
              columns: [
                { name: 'category', data_type: 'text' },
                { name: 'total_sales', data_type: 'numeric' },
              ],
              sample_rows: [{ category: 'books', total_sales: 100 }],
              row_count: 30,
              truncated: false,
              chart_type: 'bar',
            },
          },
        },
      ],
    })

    expect(message.kind).toBe('result')
    expect(message.chart).toBeNull()
    expect(message.result.row_count).toBe(30)
    expect(message.result.rows).toHaveLength(1)
  })
})
