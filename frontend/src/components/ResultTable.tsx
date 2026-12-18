import { useId, useMemo, useState } from 'react'
import { ArrowDown, ArrowUp, ArrowUpDown, Download } from 'lucide-react'
import { Button } from '@/components/ui/button'
import {
  buildCsvFilename,
  downloadCsvFile,
  formatCellValue,
  humanizeField,
  isNumericColumn,
  rowsToCsv,
  sortRows,
} from '@/utils/format'
import type { ResultColumn } from '@/types/chat'

const PAGE_SIZES = [10, 25, 50]

function SortIndicator({ active, direction }: { active: boolean; direction: 'asc' | 'desc' }) {
  if (!active) {
    return <ArrowUpDown aria-hidden="true" className="h-3 w-3 text-muted-foreground/70" />
  }
  return direction === 'asc' ? (
    <ArrowUp aria-hidden="true" className="h-3 w-3 text-foreground" />
  ) : (
    <ArrowDown aria-hidden="true" className="h-3 w-3 text-foreground" />
  )
}

const EMPTY_ARRAY: never[] = []

interface ResultTableProps {
  columns: ResultColumn[]
  rows: Array<Record<string, unknown>>
  rowCount?: number
  truncated?: boolean
  title?: string
}

export default function ResultTable({
  columns,
  rows,
  rowCount,
  truncated = false,
  title = 'Query results',
}: ResultTableProps) {
  const safeColumns = Array.isArray(columns) ? columns : EMPTY_ARRAY
  const safeRows = Array.isArray(rows) ? rows : EMPTY_ARRAY

  const [sort, setSort] = useState<{ key: string | null; direction: 'asc' | 'desc' }>({
    key: null,
    direction: 'asc',
  })
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(10)
  const [exportError, setExportError] = useState(false)
  const pageSizeId = useId()

  const sortedRows = useMemo(() => {
    if (!sort.key) return safeRows
    return sortRows(safeRows, sort.key, sort.direction)
  }, [safeRows, sort])

  const totalPages = Math.max(1, Math.ceil(sortedRows.length / pageSize))
  const currentPage = Math.min(page, totalPages)
  const startIndex = (currentPage - 1) * pageSize
  const pageRows = sortedRows.slice(startIndex, startIndex + pageSize)
  const totalRows =
    typeof rowCount === 'number' && rowCount >= safeRows.length ? rowCount : safeRows.length

  const isEmpty = safeColumns.length === 0 || safeRows.length === 0

  const toggleSort = (key: string) => {
    setPage(1)
    setSort((previous) => {
      if (previous.key !== key) return { key, direction: 'asc' }
      return { key, direction: previous.direction === 'asc' ? 'desc' : 'asc' }
    })
  }

  const handlePageSize = (event: React.ChangeEvent<HTMLSelectElement>) => {
    const nextSize = Number(event.target.value)
    setPageSize(PAGE_SIZES.includes(nextSize) ? nextSize : 10)
    setPage(1)
  }

  const handleDownload = () => {
    try {
      const csv = rowsToCsv(safeColumns, sortedRows)
      downloadCsvFile(buildCsvFilename(title), csv)
      setExportError(false)
    } catch {
      setExportError(true)
    }
  }

  if (isEmpty) {
    return (
      <div className="rounded-xl border border-dashed border-border bg-muted/40 px-4 py-5 text-sm text-muted-foreground">
        <p className="font-medium text-foreground">No rows matched your question.</p>
        <p className="mt-1 text-xs leading-relaxed">
          Try a different date range or rephrase the question.
        </p>
      </div>
    )
  }

  const rangeStart = startIndex + 1
  const rangeEnd = Math.min(startIndex + pageSize, sortedRows.length)

  return (
    <div className="space-y-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">
          Results
          <span className="ml-1.5 font-normal normal-case tracking-normal text-muted-foreground">
            {totalRows} {totalRows === 1 ? 'row' : 'rows'}
          </span>
        </p>
        <Button type="button" variant="outline" size="sm" onClick={handleDownload} className="h-8">
          <Download className="h-3.5 w-3.5" />
          Download CSV
        </Button>
      </div>

      {exportError && (
        <p role="alert" className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700">
          Could not create the CSV file in this browser.
        </p>
      )}

      {truncated && (
        <p
          role="status"
          className="rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs leading-relaxed text-amber-800"
        >
          Showing the first {safeRows.length} {safeRows.length === 1 ? 'row' : 'rows'}. Results were
          limited.
        </p>
      )}

      <div className="overflow-hidden rounded-xl border border-border bg-white">
        <div className="max-h-[28rem] overflow-auto">
          <table className="min-w-full border-separate border-spacing-0 text-sm">
            <caption className="sr-only">
              {title}. {totalRows} {totalRows === 1 ? 'row' : 'rows'} returned.
            </caption>
            <thead>
              <tr>
                {safeColumns.map((column) => {
                  const numeric = isNumericColumn(column)
                  const active = sort.key === column.name
                  const ariaSort = active
                    ? sort.direction === 'asc'
                      ? 'ascending'
                      : 'descending'
                    : 'none'
                  return (
                    <th
                      key={column.name}
                      scope="col"
                      aria-sort={ariaSort}
                      className={`sticky top-0 z-10 whitespace-nowrap border-b border-border bg-muted/70 px-3 py-2.5 text-xs font-semibold uppercase tracking-wide text-muted-foreground ${
                        numeric ? 'text-right' : 'text-left'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => toggleSort(column.name)}
                        title={`Sort by ${humanizeField(column.name)}`}
                        className={`focus-ring inline-flex items-center gap-1 rounded text-inherit transition hover:text-foreground cursor-pointer ${
                          numeric ? 'flex-row-reverse' : ''
                        }`}
                      >
                        <span>{column.name}</span>
                        <SortIndicator active={active} direction={sort.direction} />
                      </button>
                    </th>
                  )
                })}
              </tr>
            </thead>
            <tbody>
              {pageRows.map((row, rowIndex) => (
                <tr
                  key={`${startIndex + rowIndex}`}
                  className="transition-colors hover:bg-muted/40"
                >
                  {safeColumns.map((column) => {
                    const numeric = isNumericColumn(column)
                    const display = formatCellValue(row?.[column.name], column as never)
                    return (
                      <td
                        key={column.name}
                        className={`whitespace-nowrap border-b border-border/60 px-3 py-2 text-foreground ${
                          numeric ? 'text-right tabular-nums' : 'text-left'
                        }`}
                      >
                        {display}
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          <p className="text-xs text-muted-foreground">
            Showing {rangeStart}–{rangeEnd} of {totalRows} {totalRows === 1 ? 'row' : 'rows'}
          </p>
          <label htmlFor={pageSizeId} className="flex items-center gap-1.5 text-xs text-muted-foreground">
            Rows per page
            <select
              id={pageSizeId}
              value={pageSize}
              onChange={handlePageSize}
              className="focus-ring rounded-md border border-input bg-white px-2 py-1 text-xs text-foreground"
            >
              {PAGE_SIZES.map((size) => (
                <option key={size} value={size}>
                  {size}
                </option>
              ))}
            </select>
          </label>
        </div>

        {totalPages > 1 && (
          <nav aria-label="Result pages" className="flex items-center gap-2">
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setPage((value) => Math.max(1, Math.min(value, totalPages) - 1))}
              disabled={currentPage <= 1}
              className="h-7 px-2.5 text-xs"
            >
              Previous
            </Button>
            <span className="text-xs text-muted-foreground tabular-nums">
              Page {currentPage} of {totalPages}
            </span>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setPage((value) => Math.min(totalPages, Math.min(value, totalPages) + 1))}
              disabled={currentPage >= totalPages}
              className="h-7 px-2.5 text-xs"
            >
              Next
            </Button>
          </nav>
        )}
      </div>
    </div>
  )
}
