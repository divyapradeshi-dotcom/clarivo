import { useMemo, useState, type FormEvent } from 'react'
import { useUser } from '@clerk/react'
import { Link } from 'react-router-dom'
import {
  Bookmark,
  Download,
  Edit3,
  Loader2,
  Plus,
  RotateCcw,
  Search,
  Star,
  Trash2,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { askQuestion, type AskResponse } from '@/lib/api'
import {
  createSavedQueryId,
  listSavedQueries,
  saveSavedQueries,
  type SavedQuery,
  type SavedQueryTag,
} from '@/lib/saved-query-store'
import { cn } from '@/lib/utils'

const TAGS: Array<'All' | SavedQueryTag> = [
  'All',
  'Revenue',
  'Growth',
  'Retention',
  'Operations',
]

const TAG_STYLES: Record<SavedQueryTag, string> = {
  Revenue: 'border-[#005F85]/20 bg-[#e6f2f6] text-[#005F85]',
  Growth: 'border-emerald-200 bg-emerald-50 text-emerald-700',
  Retention: 'border-amber-200 bg-amber-50 text-amber-700',
  Operations: 'border-slate-200 bg-slate-100 text-slate-700',
}

export default function SavedQueriesPage() {
  const { user } = useUser()
  const userId = user?.id ?? ''
  const [queries, setQueries] = useState<SavedQuery[]>(() => listSavedQueries(userId))
  const [search, setSearch] = useState('')
  const [database, setDatabase] = useState('all')
  const [tag, setTag] = useState<'All' | SavedQueryTag>('All')
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set())
  const [editorOpen, setEditorOpen] = useState(false)
  const [editing, setEditing] = useState<SavedQuery | null>(null)
  const [title, setTitle] = useState('')
  const [question, setQuestion] = useState('')
  const [selectedDatabase, setSelectedDatabase] = useState('production_db')
  const [selectedTag, setSelectedTag] = useState<SavedQueryTag>('Revenue')
  const [sql, setSql] = useState('')
  const [runningId, setRunningId] = useState<string | null>(null)
  const [runError, setRunError] = useState<string | null>(null)
  const [runResult, setRunResult] = useState<{ query: SavedQuery; response: AskResponse } | null>(
    null,
  )

  const persist = (next: SavedQuery[]) => {
    setQueries(next)
    saveSavedQueries(userId, next)
  }

  const filteredQueries = useMemo(() => {
    const normalized = search.trim().toLowerCase()
    return [...queries]
      .filter((item) => {
        const matchesSearch =
          !normalized ||
          item.title.toLowerCase().includes(normalized) ||
          item.question.toLowerCase().includes(normalized) ||
          item.sql.toLowerCase().includes(normalized)
        const matchesDatabase = database === 'all' || item.database === database
        const matchesTag = tag === 'All' || item.tag === tag
        return matchesSearch && matchesDatabase && matchesTag
      })
      .sort((left, right) => Number(right.pinned) - Number(left.pinned))
  }, [database, queries, search, tag])

  const hasFilters = Boolean(search.trim()) || database !== 'all' || tag !== 'All'

  const openNewEditor = () => {
    setEditing(null)
    setTitle('')
    setQuestion('')
    setSelectedDatabase('production_db')
    setSelectedTag('Revenue')
    setSql('')
    setEditorOpen(true)
  }

  const openEditor = (item: SavedQuery) => {
    setEditing(item)
    setTitle(item.title)
    setQuestion(item.question)
    setSelectedDatabase(item.database)
    setSelectedTag(item.tag)
    setSql(item.sql)
    setEditorOpen(true)
  }

  const saveEditor = (event: FormEvent) => {
    event.preventDefault()
    const now = new Date().toISOString()
    if (editing) {
      persist(
        queries.map((item) =>
          item.id === editing.id
            ? {
                ...item,
                title: title.trim(),
                question: question.trim(),
                database: selectedDatabase,
                tag: selectedTag,
                sql: sql.trim(),
                updatedAt: now,
              }
            : item,
        ),
      )
    } else {
      persist([
        {
          id: createSavedQueryId(),
          title: title.trim(),
          question: question.trim(),
          database: selectedDatabase,
          tag: selectedTag,
          sql: sql.trim(),
          pinned: false,
          lastRun: 'Never',
          createdAt: now,
          updatedAt: now,
        },
        ...queries,
      ])
    }
    setEditorOpen(false)
  }

  const deleteQuery = (id: string) => {
    persist(queries.filter((item) => item.id !== id))
  }

  const togglePin = (id: string) => {
    persist(
      queries.map((item) =>
        item.id === id ? { ...item, pinned: !item.pinned, updatedAt: new Date().toISOString() } : item,
      ),
    )
  }

  const toggleSql = (id: string) => {
    setExpandedIds((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const copySql = async (item: SavedQuery) => {
    try {
      await navigator.clipboard?.writeText(item.sql)
    } catch {
      // Clipboard access can be unavailable in some browser contexts.
    }
  }

  const runQuery = async (item: SavedQuery) => {
    setRunningId(item.id)
    setRunError(null)
    try {
      const response = await askQuestion(item.question, `saved-${item.id}`)
      setRunResult({ query: item, response })
      persist(
        queries.map((candidate) =>
          candidate.id === item.id
            ? { ...candidate, lastRun: 'Just now', updatedAt: new Date().toISOString() }
            : candidate,
        ),
      )
    } catch (error) {
      setRunError(error instanceof Error ? error.message : 'The saved query could not run.')
    } finally {
      setRunningId(null)
    }
  }

  const exportRunCsv = () => {
    if (!runResult) return
    const { response } = runResult
    const lines = [
      response.columns.join(','),
      ...response.rows.map((row) =>
        row
          .map((value) => `"${String(value ?? '').replace(/"/g, '""')}"`)
          .join(','),
      ),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `${runResult.query.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.csv`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="h-full min-h-0 overflow-y-auto bg-[#f8fafc]">
      <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-7 pb-8 sm:px-6 lg:px-8 sm:py-9">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#1e293b] sm:text-3xl">
              Saved Queries !!
            </h1>
            <p className="mt-1 text-sm text-[#64748b] sm:text-[15px]">
              Keep your favorite data questions handy and run them again in one click.
            </p>
          </div>
          <Button
            type="button"
            onClick={openNewEditor}
            className="h-10 shrink-0 rounded-xl bg-[#005F85] px-4 font-semibold hover:bg-[#004D6B]"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            New Saved Query
          </Button>
        </div>

        {runError && (
          <div role="alert" className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
            {runError}
          </div>
        )}

        <section className="space-y-3.5 rounded-2xl border border-[#e2e8f0] bg-white p-4 shadow-xs sm:p-5">
          <div className="flex flex-col gap-3 md:flex-row md:items-center">
            <div className="relative min-w-0 flex-1">
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94a3b8]"
                aria-hidden="true"
              />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search saved queries by title, question, or SQL..."
                aria-label="Search saved queries"
                className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] py-2.5 pl-10 pr-4 text-sm text-[#1e293b] outline-none placeholder:text-[#94a3b8] focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15"
              />
            </div>
            <select
              value={database}
              onChange={(event) => setDatabase(event.target.value)}
              aria-label="Filter by database"
              className="rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 text-sm font-medium text-[#1e293b] outline-none md:w-52"
            >
              <option value="all">All databases</option>
              <option value="production_db">production_db</option>
              <option value="analytics_warehouse">analytics_warehouse</option>
              <option value="sales_crm">sales_crm</option>
            </select>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
            <div className="flex flex-wrap items-center gap-2">
              {TAGS.map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => setTag(item)}
                  className={cn(
                    'rounded-full px-3 py-1.5 text-xs transition-colors',
                    tag === item
                      ? 'bg-[#005F85] font-semibold text-white'
                      : 'border border-[#e2e8f0] bg-[#f8fafc] font-medium text-[#475569] hover:border-[#005F85]/20 hover:bg-[#e6f2f6] hover:text-[#005F85]',
                  )}
                >
                  {item}
                </button>
              ))}
            </div>
            {hasFilters && (
              <button
                type="button"
                onClick={() => {
                  setSearch('')
                  setDatabase('all')
                  setTag('All')
                }}
                className="text-xs font-semibold text-[#005F85]"
              >
                Reset filters
              </button>
            )}
          </div>
        </section>

        {filteredQueries.length === 0 ? (
          <section className="rounded-2xl border border-[#e2e8f0] bg-white p-10 text-center shadow-xs sm:p-14">
            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#e6f2f6] text-[#005F85]">
              <Bookmark className="h-6 w-6" aria-hidden="true" />
            </div>
            <h2 className="text-lg font-bold text-[#1e293b]">No saved queries match</h2>
            <p className="mx-auto mt-1 max-w-sm text-sm text-[#64748b]">
              Clear your filters or save a new query to keep it handy.
            </p>
            <Button
              type="button"
              onClick={openNewEditor}
              className="mt-5 rounded-xl bg-[#005F85] hover:bg-[#004D6B]"
            >
              <Plus className="h-4 w-4" aria-hidden="true" />
              New Saved Query
            </Button>
          </section>
        ) : (
          <section className="grid grid-cols-1 gap-5 md:grid-cols-2">
            {filteredQueries.map((item) => {
              const expanded = expandedIds.has(item.id)
              return (
                <article
                  key={item.id}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs transition-colors hover:border-[#005F85]/35"
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="truncate text-base font-bold text-[#1e293b]">{item.title}</h3>
                        <div className="mt-1.5 flex flex-wrap items-center gap-2">
                          <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#1e293b]">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                            {item.database}
                          </span>
                          <span
                            className={cn(
                              'inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-semibold',
                              TAG_STYLES[item.tag],
                            )}
                          >
                            {item.tag}
                          </span>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => togglePin(item.id)}
                        aria-label={item.pinned ? 'Unpin query' : 'Pin query'}
                        className={cn(
                          'shrink-0 rounded-xl border p-1.5',
                          item.pinned
                            ? 'border-amber-200 bg-amber-50 text-amber-500'
                            : 'border-transparent text-[#94a3b8] hover:border-amber-200 hover:bg-amber-50',
                        )}
                      >
                        <Star className={cn('h-4 w-4', item.pinned && 'fill-current')} aria-hidden="true" />
                      </button>
                    </div>
                    <p className="text-sm leading-relaxed text-[#475569]">{item.question}</p>
                    {expanded && (
                      <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                        <div className="flex items-center justify-between border-b border-slate-200 bg-slate-100/70 px-3 py-1.5">
                          <span className="font-mono text-[10px] font-semibold uppercase tracking-wider text-[#64748b]">
                            SQL
                          </span>
                          <button
                            type="button"
                            onClick={() => void copySql(item)}
                            className="text-[11px] font-semibold text-[#005F85]"
                          >
                            Copy SQL
                          </button>
                        </div>
                        <pre className="overflow-x-auto p-3 font-mono text-xs leading-relaxed text-[#1e293b]">
                          {item.sql}
                        </pre>
                      </div>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
                    <span className="text-xs text-[#64748b]">Last run {item.lastRun}</span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => toggleSql(item.id)}
                        className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-[#64748b] hover:bg-[#e6f2f6]/60 hover:text-[#005F85]"
                      >
                        {expanded ? 'Hide SQL' : 'View SQL'}
                      </button>
                      <button
                        type="button"
                        onClick={() => openEditor(item)}
                        aria-label={`Edit ${item.title}`}
                        className="rounded-lg p-1.5 text-[#94a3b8] hover:bg-slate-100 hover:text-[#1e293b]"
                      >
                        <Edit3 className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <button
                        type="button"
                        onClick={() => deleteQuery(item.id)}
                        aria-label={`Delete ${item.title}`}
                        className="rounded-lg p-1.5 text-[#94a3b8] hover:bg-rose-50 hover:text-rose-600"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                      <Button
                        type="button"
                        size="sm"
                        onClick={() => void runQuery(item)}
                        disabled={runningId === item.id}
                        className="h-8 rounded-xl bg-[#005F85] text-xs font-semibold hover:bg-[#004D6B]"
                      >
                        {runningId === item.id ? (
                          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                        ) : (
                          <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        Run Now
                      </Button>
                    </div>
                  </div>
                </article>
              )
            })}
          </section>
        )}
      </div>

      {editorOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="saved-query-editor-title"
        >
          <form
            onSubmit={saveEditor}
            className="w-full max-w-lg overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <h3 id="saved-query-editor-title" className="text-base font-bold text-[#1e293b]">
                {editing ? 'Edit Saved Query' : 'New Saved Query'}
              </h3>
              <button
                type="button"
                onClick={() => setEditorOpen(false)}
                aria-label="Close modal"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="space-y-4 p-6">
              <label className="block">
                <span className="mb-1.5 block text-xs font-semibold text-[#1e293b]">Title</span>
                <input
                  required
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 text-sm outline-none focus:border-[#005F85]"
                />
              </label>
              <label className="block">
                <span className="mb-1.5 block text-xs font-semibold text-[#1e293b]">
                  Plain-English Question
                </span>
                <input
                  required
                  value={question}
                  onChange={(event) => setQuestion(event.target.value)}
                  className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 text-sm outline-none focus:border-[#005F85]"
                />
              </label>
              <div className="grid grid-cols-1 gap-3.5 sm:grid-cols-2">
                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold text-[#1e293b]">Database</span>
                  <select
                    value={selectedDatabase}
                    onChange={(event) => setSelectedDatabase(event.target.value)}
                    className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 font-mono text-sm"
                  >
                    <option value="production_db">production_db</option>
                    <option value="analytics_warehouse">analytics_warehouse</option>
                    <option value="sales_crm">sales_crm</option>
                  </select>
                </label>
                <label className="block">
                  <span className="mb-1.5 block text-xs font-semibold text-[#1e293b]">Tag / Folder</span>
                  <select
                    value={selectedTag}
                    onChange={(event) => setSelectedTag(event.target.value as SavedQueryTag)}
                    className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 text-sm"
                  >
                    {TAGS.filter((item): item is SavedQueryTag => item !== 'All').map((item) => (
                      <option key={item}>{item}</option>
                    ))}
                  </select>
                </label>
              </div>
              <label className="block">
                <span className="mb-1.5 block text-xs font-semibold text-[#1e293b]">SQL Query</span>
                <textarea
                  required
                  rows={4}
                  value={sql}
                  onChange={(event) => setSql(event.target.value)}
                  className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 font-mono text-xs leading-relaxed outline-none focus:border-[#005F85]"
                />
              </label>
            </div>
            <div className="flex items-center justify-end gap-2.5 border-t border-slate-100 bg-slate-50/70 px-6 py-4">
              <Button type="button" variant="outline" onClick={() => setEditorOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" className="bg-[#005F85] hover:bg-[#004D6B]">
                Save Query
              </Button>
            </div>
          </form>
        </div>
      )}

      {runResult && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="saved-query-results-title"
        >
          <div className="w-full max-w-2xl overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
              <div>
                <h3 id="saved-query-results-title" className="text-base font-bold text-[#1e293b]">
                  {runResult.query.title}
                </h3>
                <p className="mt-0.5 font-mono text-xs text-[#64748b]">
                  {runResult.query.database} • {(runResult.response.durationMs / 1000).toFixed(1)}s
                </p>
              </div>
              <button
                type="button"
                onClick={() => setRunResult(null)}
                aria-label="Close results"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="space-y-4 p-6">
              <p className="text-sm text-[#475569]">{runResult.response.answer}</p>
              <div className="overflow-x-auto rounded-xl border border-[#e2e8f0]">
                <table className="w-full border-collapse text-left">
                  <thead className="border-b border-[#e2e8f0] bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-[#64748b]">
                    <tr>
                      {runResult.response.columns.map((column) => (
                        <th key={column} className="whitespace-nowrap px-4 py-2.5">{column}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 text-sm">
                    {runResult.response.rows.map((row, rowIndex) => (
                      <tr key={rowIndex}>
                        {row.map((cell, cellIndex) => (
                          <td
                            key={`${rowIndex}-${cellIndex}`}
                            className="whitespace-nowrap px-4 py-2.5 text-[#475569]"
                          >
                            {String(cell ?? '')}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2.5 border-t border-slate-100 bg-slate-50/70 px-6 py-4">
              <Link to="/ask" className="text-xs font-semibold text-[#005F85]">
                Open in Ask workspace →
              </Link>
              <div className="flex items-center gap-2">
                <Button type="button" variant="outline" size="sm" onClick={exportRunCsv}>
                  <Download className="h-3.5 w-3.5" aria-hidden="true" />
                  Export CSV
                </Button>
                <Button
                  type="button"
                  size="sm"
                  onClick={() => setRunResult(null)}
                  className="bg-[#005F85] hover:bg-[#004D6B]"
                >
                  Done
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
