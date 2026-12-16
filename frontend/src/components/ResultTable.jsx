import { useId, useMemo, useState } from 'react'
import {
  buildCsvFilename,
  downloadCsvFile,
  formatCellValue,
  humanizeField,
  isNumericColumn,
  rowsToCsv,
  sortRows,
} from '../utils/format'

const PAGE_SIZES = [10, 25, 50]

function SortIndicator({ active, direction }) {
  if (!active) {
    return (
      <span aria-hidden="true" className="text-[10px] text-slate-400">
        ↕
      </span>
    )
  }
  return (
    <span aria-hidden="true" className="text-[10px] text-indigo-600">
      {direction === 'asc' ? '▲' : '▼'}
    </span>
  )
}

const EMPTY_ARRAY = []

export default function ResultTable({
  columns,
  rows,
  rowCount,
  truncated = false,
  title = 'Query results',
}) {
  const safeColumns = Array.isArray(columns) ? columns : EMPTY_ARRAY
  const safeRows = Array.isArray(rows) ? rows : EMPTY_ARRAY

  const [sort, setSort] = useState({ key: null, direction: 'asc' })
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

  const toggleSort = (key) => {
    setPage(1)
    setSort((previous) => {
      if (previous.key !== key) return { key, direction: 'asc' }
      return { key, direction: previous.direction === 'asc' ? 'desc' : 'asc' }
    })
  }

  const handlePageSize = (event) => {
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
      <div className="rounded-xl border border-dashed border-slate-200 bg-slate-50 px-4 py-5 text-sm text-slate-600">
        <p className="font-medium text-slate-700">No rows matched your question.</p>
        <p className="mt-1 text-xs leading-relaxed text-slate-500">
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
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          Results
          <span className="ml-1.5 font-normal normal-case tracking-normal text-slate-400">
            {totalRows} {totalRows === 1 ? 'row' : 'rows'}
          </span>
        </p>
        <button
          type="button"
          onClick={handleDownload}
          className="focus-ring inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50"
        >
          <svg aria-hidden="true" viewBox="0 0 20 20" fill="currentColor" className="h-3.5 w-3.5">
            <path d="M10.75 2.75a.75.75 0 0 0-1.5 0v8.614L6.295 8.235a.75.75 0 1 0-1.09 1.03l4.25 4.5a.75.75 0 0 0 1.09 0l4.25-4.5a.75.75 0 0 0-1.09-1.03l-2.955 3.129V2.75Z" />
            <path d="M3.5 12.75a.75.75 0 0 0-1.5 0v2.5A2.75 2.75 0 0 0 4.75 18h10.5A2.75 2.75 0 0 0 18 15.25v-2.5a.75.75 0 0 0-1.5 0v2.5c0 .69-.56 1.25-1.25 1.25H4.75c-.69 0-1.25-.56-1.25-1.25v-2.5Z" />
          </svg>
          Download CSV
        </button>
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

      <div className="overflow-hidden rounded-xl border border-slate-200">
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
                      className={`sticky top-0 z-10 whitespace-nowrap border-b border-slate-200 bg-slate-50 px-3 py-2 text-xs font-semibold uppercase tracking-wide text-slate-600 ${
                        numeric ? 'text-right' : 'text-left'
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => toggleSort(column.name)}
                        title={`Sort by ${humanizeField(column.name)}`}
                        className={`focus-ring inline-flex items-center gap-1 rounded text-inherit transition hover:text-indigo-700 ${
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
                  className="transition-colors hover:bg-slate-50"
                >
                  {safeColumns.map((column) => {
                    const numeric = isNumericColumn(column)
                    const display = formatCellValue(row?.[column.name], column)
                    return (
                      <td
                        key={column.name}
                        className={`whitespace-nowrap border-b border-slate-100 px-3 py-2 text-slate-700 ${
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
          <p className="text-xs text-slate-500">
            Showing {rangeStart}–{rangeEnd} of {totalRows} {totalRows === 1 ? 'row' : 'rows'}
          </p>
          <label htmlFor={pageSizeId} className="flex items-center gap-1.5 text-xs text-slate-500">
            Rows per page
            <select
              id={pageSizeId}
              value={pageSize}
              onChange={handlePageSize}
              className="focus-ring rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"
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
            <button
              type="button"
              onClick={() => setPage((value) => Math.max(1, Math.min(value, totalPages) - 1))}
              disabled={currentPage <= 1}
              className="focus-ring rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Previous
            </button>
            <span className="text-xs text-slate-600">
              Page {currentPage} of {totalPages}
            </span>
            <button
              type="button"
              onClick={() => setPage((value) => Math.min(totalPages, Math.min(value, totalPages) + 1))}
              disabled={currentPage >= totalPages}
              className="focus-ring rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Next
            </button>
          </nav>
        )}
      </div>
    </div>
  )
}
