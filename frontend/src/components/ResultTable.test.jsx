import { afterEach, describe, expect, it, vi } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import ResultTable from './ResultTable'

const simpleColumns = [
  { name: 'name', data_type: 'text' },
  { name: 'value', data_type: 'numeric' },
]

function makeSimpleRows(count) {
  return Array.from({ length: count }, (_, index) => ({
    name: `Row ${index}`,
    value: index,
  }))
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('ResultTable', () => {
  it('renders columns, formatted values, alignment and scoped headers', () => {
    const columns = [
      { name: 'customer_state', data_type: 'text' },
      { name: 'order_date', data_type: 'date' },
      { name: 'total_revenue', data_type: 'numeric' },
      { name: 'order_count', data_type: 'numeric' },
    ]
    const rows = [
      { customer_state: 'SP', order_date: '2017-11-15', total_revenue: 13591643.7, order_count: 1200 },
      { customer_state: null, order_date: null, total_revenue: null, order_count: null },
    ]

    render(<ResultTable columns={columns} rows={rows} rowCount={2} />)

    const headers = screen.getAllByRole('columnheader')
    expect(headers).toHaveLength(4)
    headers.forEach((header) => expect(header).toHaveAttribute('scope', 'col'))

    const table = screen.getByRole('table')
    expect(within(table).getByText('13,591,643.70')).toHaveClass('text-right')
    expect(within(table).getByText('1,200')).toHaveClass('text-right')
    expect(within(table).getByText('Nov 15, 2017')).toHaveClass('text-left')
    expect(within(table).getByText('SP')).toHaveClass('text-left')
    expect(within(table).getAllByText('—')).toHaveLength(4)

    expect(screen.getByText('Showing 1–2 of 2 rows')).toBeInTheDocument()
  })

  it('sorts by clicking a column header and toggles direction', async () => {
    const user = userEvent.setup()
    const rows = [
      { name: 'b', value: 2 },
      { name: 'a', value: null },
      { name: 'c', value: 10 },
    ]

    render(
      <ResultTable
        columns={simpleColumns}
        rows={rows}
        rowCount={3}
        title="Sortable"
      />,
    )

    const valueHeader = screen.getByRole('columnheader', { name: 'value' })
    const sortButton = within(valueHeader).getByRole('button', { name: 'value' })
    expect(valueHeader).toHaveAttribute('aria-sort', 'none')

    const firstColumnCells = () =>
      Array.from(document.querySelectorAll('tbody tr')).map(
        (row) => row.querySelectorAll('td')[0].textContent,
      )

    await user.click(sortButton)
    expect(valueHeader).toHaveAttribute('aria-sort', 'ascending')
    // Nulls stay last in both directions.
    expect(firstColumnCells()).toEqual(['b', 'c', 'a'])

    await user.click(sortButton)
    expect(valueHeader).toHaveAttribute('aria-sort', 'descending')
    expect(firstColumnCells()).toEqual(['c', 'b', 'a'])

    await user.click(within(screen.getByRole('columnheader', { name: 'name' })).getByRole('button'))
    expect(
      screen.getByRole('columnheader', { name: 'name' }),
    ).toHaveAttribute('aria-sort', 'ascending')
    expect(valueHeader).toHaveAttribute('aria-sort', 'none')
    expect(firstColumnCells()).toEqual(['a', 'b', 'c'])
  })

  it('paginates with 10, 25 and 50 rows per page', async () => {
    const user = userEvent.setup()
    const rows = makeSimpleRows(12)

    render(<ResultTable columns={simpleColumns} rows={rows} rowCount={12} />)

    expect(screen.getByText('Showing 1–10 of 12 rows')).toBeInTheDocument()
    expect(screen.getByText('Row 0')).toBeInTheDocument()
    expect(screen.getByText('Row 9')).toBeInTheDocument()
    expect(screen.queryByText('Row 10')).not.toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByText('Showing 11–12 of 12 rows')).toBeInTheDocument()
    expect(screen.getByText('Row 10')).toBeInTheDocument()
    expect(screen.getByText('Row 11')).toBeInTheDocument()
    expect(screen.queryByText('Row 0')).not.toBeInTheDocument()
    expect(screen.getByText('Page 2 of 2')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next' })).toBeDisabled()

    await user.click(screen.getByRole('button', { name: 'Previous' }))
    expect(screen.getByText('Row 0')).toBeInTheDocument()

    await user.selectOptions(screen.getByLabelText('Rows per page'), '25')
    expect(screen.getByText('Showing 1–12 of 12 rows')).toBeInTheDocument()
    expect(screen.getByText('Row 11')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Next' })).not.toBeInTheDocument()

    await user.selectOptions(screen.getByLabelText('Rows per page'), '50')
    expect(screen.getByText('Showing 1–12 of 12 rows')).toBeInTheDocument()
  })

  it('resets to the first page when sorting and when changing page size', async () => {
    const user = userEvent.setup()
    render(
      <ResultTable columns={simpleColumns} rows={makeSimpleRows(30)} rowCount={30} />,
    )

    await user.click(screen.getByRole('button', { name: 'Next' }))
    expect(screen.getByText('Showing 11–20 of 30 rows')).toBeInTheDocument()

    await user.click(within(screen.getByRole('columnheader', { name: 'value' })).getByRole('button'))
    expect(screen.getByText('Showing 1–10 of 30 rows')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 3')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Next' }))
    await user.selectOptions(screen.getByLabelText('Rows per page'), '25')
    expect(screen.getByText('Showing 1–25 of 30 rows')).toBeInTheDocument()
    expect(screen.getByText('Page 1 of 2')).toBeInTheDocument()
  })

  it('shows the truncated notice when the backend limited the result', () => {
    render(
      <ResultTable
        columns={simpleColumns}
        rows={makeSimpleRows(12)}
        rowCount={12}
        truncated
      />,
    )

    expect(screen.getByRole('status')).toHaveTextContent(
      'Showing the first 12 rows. Results were limited.',
    )
  })

  it('shows a friendly empty state without a table or CSV button', () => {
    const { rerender } = render(
      <ResultTable columns={simpleColumns} rows={[]} rowCount={0} />,
    )

    expect(screen.getByText('No rows matched your question.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
    expect(screen.queryByRole('button', { name: /Download CSV/ })).not.toBeInTheDocument()

    rerender(<ResultTable columns={[]} rows={[{ value: 1 }]} rowCount={1} />)
    expect(screen.getByText('No rows matched your question.')).toBeInTheDocument()
    expect(screen.queryByRole('table')).not.toBeInTheDocument()
  })

  it('downloads a CSV of the returned rows with escaping and formula protection', async () => {
    const user = userEvent.setup()
    const originalCreate = URL.createObjectURL
    const originalRevoke = URL.revokeObjectURL
    let capturedBlob = null
    let downloadedName = ''
    URL.createObjectURL = vi.fn((blob) => {
      capturedBlob = blob
      return 'blob:mock-url'
    })
    URL.revokeObjectURL = vi.fn()
    const clickSpy = vi
      .spyOn(HTMLAnchorElement.prototype, 'click')
      .mockImplementation(function clickDownload() {
        downloadedName = this.download
      })

    try {
      const columns = [
        { name: 'customer', data_type: 'text' },
        { name: 'revenue', data_type: 'numeric' },
      ]
      const rows = [
        { customer: '=SUM(A1:A2)', revenue: 1000 },
        { customer: 'Smith, "JJ"', revenue: -5 },
        { customer: '@cmd', revenue: null },
      ]

      render(
        <ResultTable
          columns={columns}
          rows={rows}
          rowCount={3}
          title="Revenue by customer"
        />,
      )

      await user.click(screen.getByRole('button', { name: /Download CSV/ }))

      expect(clickSpy).toHaveBeenCalledTimes(1)
      expect(downloadedName).toBe('revenue-by-customer.csv')
      expect(URL.createObjectURL).toHaveBeenCalledTimes(1)
      expect(URL.revokeObjectURL).toHaveBeenCalledWith('blob:mock-url')

      // Blob.text() strips the UTF-8 BOM, so check the raw bytes for it separately.
      const bytes = new Uint8Array(await capturedBlob.arrayBuffer())
      expect(Array.from(bytes.slice(0, 3))).toEqual([0xef, 0xbb, 0xbf])
      expect(capturedBlob.type).toBe('text/csv;charset=utf-8;')

      const csv = await capturedBlob.text()
      expect(csv).toBe(
        [
          'customer,revenue',
          "'=SUM(A1:A2),1000",
          '"Smith, ""JJ""",-5',
          "'@cmd,",
        ].join('\r\n'),
      )
    } finally {
      URL.createObjectURL = originalCreate
      URL.revokeObjectURL = originalRevoke
    }
  })

  it('renders cells as text and never as HTML', () => {
    const columns = [{ name: 'note', data_type: 'text' }]
    const rows = [{ note: '<img src=x onerror="alert(1)">' }]
    const { container } = render(
      <ResultTable columns={columns} rows={rows} rowCount={1} />,
    )

    expect(screen.getByText('<img src=x onerror="alert(1)">')).toBeInTheDocument()
    expect(container.querySelector('img')).toBeNull()
  })
})
