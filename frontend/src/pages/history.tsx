import { useMemo, useState } from 'react'
import { useUser } from '@clerk/react'
import { Link } from 'react-router-dom'
import {
  Clock3,
  Code2,
  Copy,
  Plus,
  RotateCcw,
  Search,
  Star,
  Trash2,
  X,
} from 'lucide-react'
import { Button } from '@/components/ui/button'
import { listChats, type SavedChat } from '@/lib/chat-store'
import { cn } from '@/lib/utils'

type HistoryGroup = 'Today' | 'Yesterday' | 'Earlier this week'

interface HistoryItem {
  id: number
  group: HistoryGroup
  question: string
  database: 'production_db' | 'analytics_warehouse' | 'sales_crm'
  timestamp: string
  rows: number
  starred: boolean
  sql: string
}

const INITIAL_HISTORY: HistoryItem[] = [
  {
    id: 1,
    group: 'Today',
    question: 'Top 10 customers by revenue over the last 12 months',
    database: 'production_db',
    timestamp: '2:14 PM',
    rows: 10,
    starred: true,
    sql: `SELECT c.company_name AS customer,
       c.region,
       COUNT(o.id) AS orders,
       ROUND(SUM(o.total_amount), 2) AS total_revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'completed'
GROUP BY c.company_name, c.region
ORDER BY total_revenue DESC
LIMIT 10;`,
  },
  {
    id: 2,
    group: 'Today',
    question: 'Monthly signups this year broken down by Pro plan',
    database: 'analytics_warehouse',
    timestamp: '11:42 AM',
    rows: 6,
    starred: false,
    sql: `SELECT TO_CHAR(created_at, 'Mon YYYY') AS month,
       COUNT(*) AS signups,
       COUNT(*) FILTER (WHERE plan = 'pro') AS pro_signups
FROM users
WHERE created_at >= DATE_TRUNC('year', CURRENT_DATE)
GROUP BY month, DATE_TRUNC('month', created_at)
ORDER BY DATE_TRUNC('month', created_at);`,
  },
  {
    id: 3,
    group: 'Yesterday',
    question: 'Average order value by region',
    database: 'production_db',
    timestamp: '4:55 PM',
    rows: 4,
    starred: true,
    sql: `SELECT c.region,
       COUNT(o.id) AS total_orders,
       ROUND(AVG(o.total_amount), 2) AS avg_order_value
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'completed'
GROUP BY c.region
ORDER BY avg_order_value DESC;`,
  },
  {
    id: 4,
    group: 'Yesterday',
    question: 'Open enterprise deals expected to close this quarter',
    database: 'sales_crm',
    timestamp: '10:18 AM',
    rows: 14,
    starred: false,
    sql: `SELECT account_name,
       owner_name,
       stage,
       deal_value,
       expected_close_date
FROM opportunities
WHERE segment = 'Enterprise'
  AND stage NOT IN ('Closed Won', 'Closed Lost')
ORDER BY deal_value DESC;`,
  },
  {
    id: 5,
    group: 'Earlier this week',
    question: 'Churn rate by plan tier last quarter',
    database: 'analytics_warehouse',
    timestamp: 'Dec 15, 3:20 PM',
    rows: 4,
    starred: false,
    sql: `SELECT plan_tier,
       COUNT(*) FILTER (WHERE status = 'churned') AS churned_accounts,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'churned') / COUNT(*), 2) AS churn_rate_pct
FROM subscriptions
WHERE billing_quarter = '2026-Q3'
GROUP BY plan_tier
ORDER BY churn_rate_pct ASC;`,
  },
  {
    id: 6,
    group: 'Earlier this week',
    question: 'Which sales reps hit over 110% of their quota?',
    database: 'sales_crm',
    timestamp: 'Dec 14, 9:05 AM',
    rows: 7,
    starred: false,
    sql: `SELECT rep_name,
       region,
       ROUND(SUM(closed_amount), 2) AS total_closed,
       ROUND(100.0 * SUM(closed_amount) / quota, 1) AS quota_attainment
FROM sales_performance
GROUP BY rep_name, region, quota
HAVING 100.0 * SUM(closed_amount) / quota > 110
ORDER BY quota_attainment DESC;`,
  },
]

const DATABASE_DOTS: Record<HistoryItem['database'], string> = {
  production_db: 'bg-emerald-500',
  analytics_warehouse: 'bg-sky-500',
  sales_crm: 'bg-indigo-500',
}

const GROUP_ORDER: HistoryGroup[] = ['Today', 'Yesterday', 'Earlier this week']

export default function HistoryPage() {
  const { user } = useUser()
  const userId = user?.id ?? ''
  const [pastChats] = useState<SavedChat[]>(() => listChats(userId))
  const [items, setItems] = useState(INITIAL_HISTORY)
  const [search, setSearch] = useState('')
  const [database, setDatabase] = useState('all')
  const [starredOnly, setStarredOnly] = useState(false)
  const [expandedIds, setExpandedIds] = useState<Set<number>>(new Set())
  const [rerunItem, setRerunItem] = useState<HistoryItem | null>(null)

  const savedChatItems = useMemo(() => {
    return pastChats.map((chat, index): HistoryItem => {
      const userMessage = chat.messages.find((message) => message.role === 'user')
      const answer = chat.messages.find((message) => message.response)?.response
      return {
        id: 1000 + index,
        group: 'Today',
        question: userMessage?.content || chat.title,
        database: 'production_db',
        timestamp: new Date(chat.updatedAt).toLocaleTimeString([], {
          hour: 'numeric',
          minute: '2-digit',
        }),
        rows: answer?.rowCount ?? 0,
        starred: false,
        sql: answer?.sql ?? '-- Open this chat to view the generated SQL.',
      }
    })
  }, [pastChats])

  const allItems = useMemo(() => [...savedChatItems, ...items], [savedChatItems, items])

  const filteredItems = useMemo(() => {
    const query = search.trim().toLowerCase()
    return allItems.filter((item) => {
      const matchesSearch =
        !query ||
        item.question.toLowerCase().includes(query) ||
        item.sql.toLowerCase().includes(query)
      const matchesDatabase = database === 'all' || item.database === database
      const matchesStar = !starredOnly || item.starred
      return matchesSearch && matchesDatabase && matchesStar
    })
  }, [allItems, database, search, starredOnly])

  const hasFilters = Boolean(search.trim()) || database !== 'all' || starredOnly

  const clearFilters = () => {
    setSearch('')
    setDatabase('all')
    setStarredOnly(false)
  }

  const toggleStar = (id: number) => {
    setItems((current) =>
      current.map((item) => (item.id === id ? { ...item, starred: !item.starred } : item)),
    )
  }

  const deleteItem = (id: number) => {
    setItems((current) => current.filter((item) => item.id !== id))
  }

  const toggleSql = (id: number) => {
    setExpandedIds((current) => {
      const next = new Set(current)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const copySql = async (item: HistoryItem) => {
    try {
      await navigator.clipboard?.writeText(item.sql)
    } catch {
      // Clipboard access can be unavailable in some browser contexts.
    }
  }

  return (
    <div className="h-full min-h-0 overflow-y-auto bg-[#f8fafc]">
      <div className="mx-auto w-full max-w-4xl space-y-6 px-4 py-7 sm:px-6 lg:px-8 sm:py-9">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-[#1e293b] sm:text-3xl">
              Your History
            </h1>
            <p className="mt-1 text-sm text-[#475569] sm:text-[15px]">
              Pick up right where you left off — every question you asked, saved and ready to re-run.
            </p>
          </div>
          <Button
            asChild
            className="h-10 shrink-0 rounded-xl bg-[#005F85] px-4 font-semibold hover:bg-[#004D6B]"
          >
            <Link to="/ask">
              <Plus className="h-4 w-4" aria-hidden="true" />
              Ask a question
            </Link>
          </Button>
        </div>

        <section className="rounded-2xl border border-[#e2e8f0] bg-white p-3.5 shadow-xs sm:p-4">
          <div className="flex flex-col gap-3 md:flex-row md:items-center">
            <div className="relative min-w-0 flex-1">
              <Search
                className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-[#94a3b8]"
                aria-hidden="true"
              />
              <input
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="Search your past questions..."
                aria-label="Search your past questions"
                className="w-full rounded-xl border border-[#e2e8f0] bg-[#f8fafc] py-2.5 pl-10 pr-4 text-sm text-[#1e293b] outline-none placeholder:text-[#94a3b8] focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15"
              />
            </div>
            <div className="flex shrink-0 items-center gap-2.5">
              <select
                value={database}
                onChange={(event) => setDatabase(event.target.value)}
                aria-label="Filter by database"
                className="min-w-44 flex-1 cursor-pointer rounded-xl border border-[#e2e8f0] bg-[#f8fafc] px-3.5 py-2.5 text-sm font-medium text-[#1e293b] outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 sm:flex-initial"
              >
                <option value="all">All databases</option>
                <option value="production_db">production_db</option>
                <option value="analytics_warehouse">analytics_warehouse</option>
                <option value="sales_crm">sales_crm</option>
              </select>
              <button
                type="button"
                onClick={() => setStarredOnly((current) => !current)}
                aria-pressed={starredOnly}
                className={cn(
                  'inline-flex items-center gap-1.5 rounded-xl border px-3 py-2.5 text-sm font-medium transition-colors',
                  starredOnly
                    ? 'border-amber-200 bg-amber-50 text-amber-700'
                    : 'border-[#e2e8f0] bg-white text-[#64748b] hover:bg-slate-50',
                )}
              >
                <Star className={cn('h-4 w-4', starredOnly && 'fill-current')} aria-hidden="true" />
                <span className="hidden sm:inline">Starred</span>
              </button>
              {hasFilters && (
                <button
                  type="button"
                  onClick={clearFilters}
                  className="shrink-0 px-2 text-sm font-semibold text-[#005F85]"
                >
                  Clear
                </button>
              )}
            </div>
          </div>
        </section>

        {filteredItems.length === 0 ? (
          <section className="rounded-2xl border border-[#e2e8f0] bg-white p-10 text-center shadow-xs sm:p-14">
            <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#005F85]/10 text-[#005F85]">
              <Search className="h-6 w-6" aria-hidden="true" />
            </div>
            <h2 className="text-lg font-bold text-[#1e293b]">No matching questions found</h2>
            <p className="mx-auto mt-1 max-w-sm text-sm text-[#64748b]">
              We couldn't find any past queries matching your current search or database filter.
            </p>
            <Button
              type="button"
              onClick={clearFilters}
              className="mt-5 rounded-xl bg-[#005F85] hover:bg-[#004D6B]"
            >
              Clear filters
            </Button>
          </section>
        ) : (
          <div className="space-y-7 pb-8">
            {GROUP_ORDER.map((group) => {
              const groupItems = filteredItems.filter((item) => item.group === group)
              if (groupItems.length === 0) return null
              return (
                <section key={group} className="space-y-3">
                  <div className="flex items-center gap-2 px-1">
                    <h2 className="text-xs font-semibold uppercase tracking-wider text-[#94a3b8]">
                      {group}
                    </h2>
                    <span className="text-[11px] font-medium text-[#94a3b8]">
                      ({groupItems.length})
                    </span>
                  </div>
                  <div className="space-y-3">
                    {groupItems.map((item) => {
                      const sqlExpanded = expandedIds.has(item.id)
                      return (
                        <article
                          key={item.id}
                          className="overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xs transition-colors hover:border-[#005F85]/35"
                        >
                          <div className="p-4 sm:p-5">
                            <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                              <div className="min-w-0 flex-1 space-y-2">
                                <h3 className="text-sm font-semibold leading-snug text-[#1e293b] sm:text-[15px]">
                                  {item.question}
                                </h3>
                                <div className="flex flex-wrap items-center gap-2 text-xs text-[#64748b]">
                                  <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#1e293b]">
                                    <span className={cn('h-1.5 w-1.5 rounded-full', DATABASE_DOTS[item.database])} />
                                    {item.database}
                                  </span>
                                  <span className="inline-flex items-center gap-1">
                                    <Clock3 className="h-3.5 w-3.5 text-[#94a3b8]" aria-hidden="true" />
                                    {item.timestamp}
                                  </span>
                                  <span className="text-slate-300">•</span>
                                  <span>{item.rows} rows</span>
                                </div>
                              </div>

                              <div className="flex shrink-0 flex-wrap items-center gap-2">
                                <Button
                                  type="button"
                                  variant="outline"
                                  size="sm"
                                  onClick={() => toggleSql(item.id)}
                                  className="h-8 rounded-xl border-slate-200 text-xs text-[#64748b]"
                                >
                                  <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
                                  {sqlExpanded ? 'Hide SQL' : 'View SQL'}
                                </Button>
                                <Button
                                  type="button"
                                  size="sm"
                                  onClick={() => setRerunItem(item)}
                                  className="h-8 rounded-xl bg-[#005F85] text-xs font-semibold hover:bg-[#004D6B]"
                                >
                                  <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                                  Re-run
                                </Button>
                                {item.id < 1000 && (
                                  <>
                                    <button
                                      type="button"
                                      onClick={() => toggleStar(item.id)}
                                      aria-label={item.starred ? 'Unstar query' : 'Star query'}
                                      className={cn(
                                        'rounded-xl border p-1.5 transition-colors',
                                        item.starred
                                          ? 'border-amber-200 bg-amber-50 text-amber-500'
                                          : 'border-transparent text-[#94a3b8] hover:border-amber-200 hover:bg-amber-50 hover:text-amber-500',
                                      )}
                                    >
                                      <Star className={cn('h-4 w-4', item.starred && 'fill-current')} aria-hidden="true" />
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => deleteItem(item.id)}
                                      aria-label="Delete query"
                                      className="rounded-xl border border-transparent p-1.5 text-[#94a3b8] transition-colors hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600"
                                    >
                                      <Trash2 className="h-4 w-4" aria-hidden="true" />
                                    </button>
                                  </>
                                )}
                              </div>
                            </div>

                            {sqlExpanded && (
                              <div className="mt-4 overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                                <div className="flex items-center justify-between border-b border-slate-200 bg-slate-100/70 px-3.5 py-2">
                                  <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64748b]">
                                    Generated SQL
                                  </span>
                                  <button
                                    type="button"
                                    onClick={() => void copySql(item)}
                                    className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-[11px] font-semibold text-[#005F85] hover:bg-white"
                                  >
                                    <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                                    Copy SQL
                                  </button>
                                </div>
                                <pre className="overflow-x-auto p-4 font-mono text-xs leading-relaxed text-[#1e293b] sm:text-[13px]">
                                  <code>{item.sql}</code>
                                </pre>
                              </div>
                            )}
                          </div>
                        </article>
                      )
                    })}
                  </div>
                </section>
              )
            })}
          </div>
        )}
      </div>

      {rerunItem && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]"
          role="dialog"
          aria-modal="true"
          aria-labelledby="rerun-title"
        >
          <div className="w-full max-w-lg overflow-hidden rounded-2xl border border-[#e2e8f0] bg-white shadow-xl">
            <div className="flex items-center justify-between gap-3 border-b border-slate-100 px-6 py-4">
              <div className="min-w-0">
                <h3 id="rerun-title" className="text-base font-bold text-[#1e293b]">
                  Re-run query
                </h3>
                <p className="mt-0.5 font-mono text-xs text-[#64748b]">{rerunItem.database}</p>
              </div>
              <button
                type="button"
                onClick={() => setRerunItem(null)}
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
                <p className="text-sm font-semibold text-[#1e293b] sm:text-[15px]">
                  {rerunItem.question}
                </p>
              </div>
              <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                <div className="border-b border-slate-200 bg-slate-100/70 px-3.5 py-2">
                  <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[#64748b]">
                    SQL Preview
                  </span>
                </div>
                <pre className="overflow-x-auto p-3.5 font-mono text-xs leading-relaxed text-[#1e293b]">
                  {rerunItem.sql}
                </pre>
              </div>
            </div>
            <div className="flex items-center justify-end gap-2.5 border-t border-slate-100 bg-slate-50/70 px-6 py-4">
              <Button type="button" variant="outline" onClick={() => setRerunItem(null)}>
                Cancel
              </Button>
              <Button
                asChild
                className="bg-[#005F85] hover:bg-[#004D6B]"
              >
                <Link to="/ask">
                  Open in Ask
                  <Plus className="h-4 w-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
