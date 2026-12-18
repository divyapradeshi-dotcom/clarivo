import { useEffect, useMemo, useState } from 'react'
import { useUser } from '@clerk/react'
import { Link } from 'react-router-dom'
import {
  CheckCircle2,
  ChevronRight,
  Code2,
  Database,
  Download,
  MessageSquare,
  Zap,
  X,
} from 'lucide-react'
import BarChart from '@/components/charts/bar-chart'
import { Button } from '@/components/ui/button'
import { listChats, type SavedChat } from '@/lib/chat-store'
import { getApiAuthToken } from '@/lib/api-auth'
import { getApiBaseUrl } from '@/lib/api'

type TimeRange = '7d' | '30d' | 'qtr'

interface SchemaPayload {
  database: string
  tables: unknown[]
}

interface HealthPayload {
  status: 'healthy' | 'unhealthy' | string
  connections?: {
    business_db?: 'connected' | 'disconnected' | string
  }
}

interface RecentQuery {
  id: string
  question: string
  database: string
  durationMs: number
  status: 'Completed' | 'Clarification'
  sql: string
  updatedAt: string
}

const rangeLabels: Record<TimeRange, { label: string; subtitle: string; days: number }> = {
  '7d': { label: 'Last 7 days', subtitle: 'Plain-English queries run over the last 7 days', days: 7 },
  '30d': { label: 'Last 30 days', subtitle: 'Plain-English queries run over the last 30 days', days: 30 },
  qtr: { label: 'This quarter', subtitle: 'Plain-English queries run this quarter', days: 90 },
}

function escapeCsv(value: string): string {
  return `"${value.replace(/"/g, '""')}"`
}

export default function DashboardPage() {
  const { user } = useUser()
  const userId = user?.id ?? ''
  const [range, setRange] = useState<TimeRange>('30d')
  const [database, setDatabase] = useState('all')
  const [health, setHealth] = useState<HealthPayload | null>(null)
  const [schema, setSchema] = useState<SchemaPayload | null>(null)
  const [sqlModal, setSqlModal] = useState<RecentQuery | null>(null)
  const [chats, setChats] = useState<SavedChat[]>(() => listChats(userId))

  useEffect(() => {
    setChats(listChats(userId))
  }, [userId])

  useEffect(() => {
    let cancelled = false

    const loadLiveStatus = async () => {
      try {
        const healthResponse = await fetch(`${getApiBaseUrl()}/health`)
        if (healthResponse.ok) {
          const payload = (await healthResponse.json()) as HealthPayload
          if (!cancelled) setHealth(payload)
        }
      } catch {
        // Leave health unavailable rather than displaying synthetic status.
      }

      try {
        const token = await getApiAuthToken()
        const headers: Record<string, string> = token ? { Authorization: `Bearer ${token}` } : {}
        const schemaResponse = await fetch(`${getApiBaseUrl()}/api/schema`, { headers })
        if (schemaResponse.ok) {
          const payload = (await schemaResponse.json()) as SchemaPayload
          if (!cancelled) setSchema(payload)
        }
      } catch {
        // Schema metadata is optional when authentication is unavailable.
      }
    }

    void loadLiveStatus()
    return () => {
      cancelled = true
    }
  }, [])

  const recentQueries = useMemo<RecentQuery[]>(() => {
    const queries: RecentQuery[] = []
    for (const chat of chats) {
      const userMessages = chat.messages.filter((message) => message.role === 'user')
      for (const message of userMessages) {
        const messageIndex = chat.messages.findIndex((candidate) => candidate.id === message.id)
        const assistant = chat.messages
          .slice(messageIndex + 1)
          .find((candidate) => candidate.role === 'assistant')
        const response = assistant?.response
        queries.push({
          id: assistant?.id ?? message.id,
          question: message.content,
          database: schema?.database || 'business_db',
          durationMs: response?.durationMs ?? 0,
          status: response?.type === 'clarification' ? 'Clarification' : 'Completed',
          sql: response?.sql ?? '-- SQL was not stored for this query.',
          updatedAt: assistant?.createdAt ?? message.createdAt,
        })
      }
    }
    return queries.sort((left, right) => right.updatedAt.localeCompare(left.updatedAt))
  }, [chats, schema])

  const filteredQueries = useMemo(() => {
    const cutoff = new Date()
    cutoff.setDate(cutoff.getDate() - rangeLabels[range].days)
    return recentQueries.filter((query) => {
      const matchesRange = new Date(query.updatedAt).getTime() >= cutoff.getTime()
      const matchesDatabase =
        database === 'all' || query.database.toLowerCase().includes(database)
      return matchesRange && matchesDatabase
    })
  }, [database, range, recentQueries])

  const questionCount = filteredQueries.length
  const durations = filteredQueries
    .map((query) => query.durationMs)
    .filter((duration) => duration > 0)
  const averageDuration =
    durations.length > 0
      ? durations.reduce((total, duration) => total + duration, 0) / durations.length
      : null
  const successfulCount = filteredQueries.filter((query) => query.status === 'Completed').length
  const successRate =
    filteredQueries.length > 0
      ? (successfulCount / filteredQueries.length) * 100
      : null

  const chartData = useMemo(() => {
    const buckets = new Map<string, number>()
    const days = rangeLabels[range].days
    const bucketCount = days <= 7 ? 7 : days <= 30 ? 4 : 3
    for (let index = bucketCount - 1; index >= 0; index -= 1) {
      const date = new Date()
      date.setDate(date.getDate() - Math.round((days / bucketCount) * index))
      buckets.set(
        days <= 7
          ? date.toLocaleDateString([], { weekday: 'short' })
          : `Week ${bucketCount - index}`,
        0,
      )
    }

    for (const query of filteredQueries) {
      const date = new Date(query.updatedAt)
      const key =
        days <= 7
          ? date.toLocaleDateString([], { weekday: 'short' })
          : `Week ${Math.max(1, bucketCount - Math.floor((Date.now() - date.getTime()) / (days * 86400000 / bucketCount)))}`
      if (buckets.has(key)) buckets.set(key, (buckets.get(key) ?? 0) + 1)
    }
    return Array.from(buckets, ([period, count]) => ({ period, questions: count }))
  }, [filteredQueries, range])

  const businessConnected = health?.connections?.business_db === 'connected'
  const tableCount = schema?.tables.length ?? null
  const databaseName = schema?.database || (businessConnected ? 'business_db' : 'Unavailable')

  const exportCsv = () => {
    if (typeof URL.createObjectURL !== 'function') return
    const lines = [
      'Question,Database,Run Time,Status',
      ...filteredQueries.map((query) =>
        [
          escapeCsv(query.question),
          escapeCsv(query.database),
          escapeCsv(`${query.durationMs}ms`),
          escapeCsv(query.status),
        ].join(','),
      ),
    ]
    const blob = new Blob([lines.join('\n')], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const anchor = document.createElement('a')
    anchor.href = url
    anchor.download = `clariva-dashboard-${range}.csv`
    anchor.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="h-full min-h-0 overflow-y-auto bg-[#f8fafc]">
      <div className="mx-auto w-full max-w-6xl space-y-6 px-4 py-7 pb-8 sm:px-6 lg:px-8 sm:py-9">
        <div className="flex flex-col justify-between gap-4 xl:flex-row xl:items-end">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#1e293b] sm:text-3xl">
              Your Dashboard !!
            </h1>
            <p className="mt-1 text-sm text-[#64748b] sm:text-[15px]">
              See how your team is turning questions into answers in plain English.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5">
            <select
              value={range}
              onChange={(event) => setRange(event.target.value as TimeRange)}
              aria-label="Select date range"
              className="rounded-xl border border-[#e2e8f0] bg-white px-3.5 py-2.5 text-sm font-medium text-[#1e293b] shadow-xs outline-none"
            >
              <option value="7d">Last 7 days</option>
              <option value="30d">Last 30 days</option>
              <option value="qtr">This quarter</option>
            </select>
            <select
              value={database}
              onChange={(event) => setDatabase(event.target.value)}
              aria-label="Filter by database"
              className="rounded-xl border border-[#e2e8f0] bg-white px-3.5 py-2.5 text-sm font-medium text-[#1e293b] shadow-xs outline-none"
            >
              <option value="all">All databases</option>
              {databaseName !== 'Unavailable' && (
                <option value={databaseName}>{databaseName}</option>
              )}
            </select>
            <Button
              type="button"
              onClick={exportCsv}
              className="h-10 rounded-xl bg-[#005F85] px-4 text-sm font-semibold hover:bg-[#004D6B]"
            >
              <Download className="h-4 w-4" aria-hidden="true" />
              Export CSV
            </Button>
          </div>
        </div>

        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <div className="space-y-3 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <MessageSquare className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">{questionCount}</p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Questions Asked</p>
            </div>
          </div>
          <div className="space-y-3 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <Zap className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">
                {averageDuration === null ? '—' : `${(averageDuration / 1000).toFixed(1)}s`}
              </p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Avg. Response Time</p>
            </div>
          </div>
          <div className="space-y-3 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">
                {successRate === null ? '—' : `${successRate.toFixed(1)}%`}
              </p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">Query Success Rate</p>
            </div>
          </div>
          <div className="space-y-3 rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#e6f2f6] text-[#005F85]">
              <Database className="h-5 w-5" aria-hidden="true" />
            </div>
            <div>
              <p className="text-2xl font-bold leading-tight text-[#1e293b]">
                {businessConnected ? '1 online' : health ? 'Offline' : '—'}
              </p>
              <p className="mt-0.5 text-xs font-medium text-[#64748b]">
                {tableCount === null ? 'Database status unavailable' : `${tableCount} tables synced`}
              </p>
            </div>
          </div>
        </section>

        <section className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs sm:p-6 lg:col-span-2">
            <h2 className="text-base font-semibold text-[#1e293b]">Questions Asked Over Time</h2>
            <p className="mt-0.5 text-xs text-[#64748b]">{rangeLabels[range].subtitle}</p>
            {chartData.length > 0 ? (
              <BarChart
                data={chartData}
                xKey="period"
                dataKey="questions"
                config={{ questions: { label: 'Questions Asked', color: '#005F85' } }}
                className="mt-4 h-[260px]"
                showLegend={false}
              />
            ) : (
              <div className="mt-4 flex h-[260px] items-center justify-center text-sm text-[#94a3b8]">
                No persisted queries in this range
              </div>
            )}
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-[#e2e8f0] bg-white p-5 shadow-xs sm:p-6">
            <div>
              <h2 className="text-base font-semibold text-[#1e293b]">Queries by Database</h2>
              <p className="mt-0.5 text-xs text-[#64748b]">Where your team asks questions</p>
            </div>
            <div
              className="mx-auto my-4 flex h-48 w-48 items-center justify-center rounded-full"
              style={{
                background:
                  businessConnected
                    ? 'conic-gradient(#005F85 0deg 360deg)'
                    : 'conic-gradient(#e2e8f0 0deg 360deg)',
              }}
            >
              <div className="flex h-28 w-28 flex-col items-center justify-center rounded-full bg-white">
                <span className="text-2xl font-bold text-[#1e293b]">{questionCount}</span>
                <span className="text-[11px] text-[#64748b]">queries</span>
              </div>
            </div>
            <div className="border-t border-slate-100 pt-3">
              <div className="flex items-center justify-between text-xs">
                <span className="flex items-center gap-2 font-mono font-medium text-[#1e293b]">
                  <span className="h-2.5 w-2.5 rounded-full bg-[#005F85]" />
                  {databaseName}
                </span>
                <span className="font-semibold text-[#1e293b]">
                  {filteredQueries.length > 0 ? '100%' : '0%'}
                </span>
              </div>
            </div>
          </div>
        </section>

        <section className="overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xs">
          <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-5 py-4 sm:px-6">
            <div>
              <h2 className="text-base font-semibold text-[#1e293b]">Recent Queries</h2>
              <p className="mt-0.5 text-xs text-[#64748b]">
                Latest persisted plain-English questions and generated SQL.
              </p>
            </div>
            <Link
              to="/history"
              className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-[#005F85]"
            >
              View all history
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left">
              <thead>
                <tr className="border-b border-[#e2e8f0] bg-slate-50 text-[11px] font-semibold uppercase tracking-wider text-[#64748b]">
                  <th className="whitespace-nowrap px-5 py-3 sm:px-6">Question</th>
                  <th className="whitespace-nowrap px-4 py-3">Database</th>
                  <th className="whitespace-nowrap px-4 py-3">Run Time</th>
                  <th className="whitespace-nowrap px-4 py-3">Status</th>
                  <th className="whitespace-nowrap px-5 py-3 text-right sm:px-6">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {filteredQueries.length === 0 ? (
                  <tr>
                    <td colSpan={5} className="px-6 py-12 text-center text-sm text-[#94a3b8]">
                      No persisted queries found in this range
                    </td>
                  </tr>
                ) : (
                  filteredQueries.slice(0, 8).map((query) => (
                    <tr key={query.id} className="transition-colors hover:bg-slate-50/80">
                      <td className="whitespace-nowrap px-5 py-3.5 text-sm font-semibold text-[#1e293b] sm:px-6">
                        {query.question}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#1e293b]">
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                          {query.database}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-sm tabular-nums text-[#64748b]">
                        {query.durationMs > 0 ? `${(query.durationMs / 1000).toFixed(1)}s` : '—'}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700">
                          <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                          {query.status}
                        </span>
                      </td>
                      <td className="whitespace-nowrap px-5 py-3.5 text-right sm:px-6">
                        <button
                          type="button"
                          onClick={() => setSqlModal(query)}
                          className="inline-flex items-center gap-1.5 rounded-lg bg-[#e6f2f6] px-3 py-1.5 text-xs font-semibold text-[#005F85] transition-colors hover:bg-[#005F85] hover:text-white"
                        >
                          <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
                          View SQL
                        </button>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      {sqlModal && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="dashboard-sql-title"
        >
          <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xl">
            <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-6 py-4">
              <div className="min-w-0">
                <h3 id="dashboard-sql-title" className="text-base font-bold text-[#1e293b]">
                  Generated SQL
                </h3>
                <p className="mt-0.5 font-mono text-xs text-[#64748b]">{sqlModal.database}</p>
              </div>
              <button
                type="button"
                onClick={() => setSqlModal(null)}
                aria-label="Close"
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="space-y-4 p-6">
              <div>
                <p className="mb-1 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                  Question
                </p>
                <p className="text-sm font-semibold text-[#1e293b]">{sqlModal.question}</p>
              </div>
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                <div className="border-b border-slate-200 bg-slate-100/70 px-3.5 py-2">
                  <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64748b]">
                    SQL Query
                  </span>
                </div>
                <pre className="overflow-x-auto p-4 font-mono text-xs leading-relaxed text-[#1e293b]">
                  {sqlModal.sql}
                </pre>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2.5 border-t border-slate-100 bg-slate-50/70 px-6 py-4">
              <Button type="button" variant="outline" onClick={() => setSqlModal(null)}>
                Close
              </Button>
              <Button asChild className="bg-[#005F85] hover:bg-[#004D6B]">
                <Link to="/ask">
                  Open in Ask
                  <ChevronRight className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
