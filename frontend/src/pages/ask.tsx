import { useEffect, useMemo, useRef, useState, type KeyboardEvent } from 'react'
import { useUser } from '@clerk/react'
import { useSearchParams } from 'react-router-dom'
import {
  AlertCircle,
  ArrowRight,
  Check,
  ChevronDown,
  Code2,
  Copy,
  Database,
  Download,
  Loader2,
  MessageSquare,
  Plus,
  Send,
  ShieldCheck,
  Sparkles,
  ThumbsDown,
  ThumbsUp,
} from 'lucide-react'
import BarChart from '@/components/charts/bar-chart'
import LineChart from '@/components/charts/line-chart'
import { Alert, AlertDescription, AlertTitle } from '@/components/ui/alert'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { Collapsible, CollapsibleContent, CollapsibleTrigger } from '@/components/ui/collapsible'
import { Skeleton } from '@/components/ui/skeleton'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Textarea } from '@/components/ui/textarea'
import ClarificationPrompt from '@/components/ClarificationPrompt'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { askQuestion, AskApiError, type AskClarificationQuestion, type AskHistoryTurn, type AskResponse } from '@/lib/api'
import {
  createId,
  getChat,
  makeChatTitle,
  saveChat,
  type ChatFeedbackValue,
  type ChatMessage,
} from '@/lib/chat-store'
import {
  formatColumnLabel,
  formatCurrency,
  formatDuration,
  formatNumber,
  formatResultValue,
  isCurrencyColumn,
} from '@/lib/format'
import { cn } from '@/lib/utils'

const SUGGESTIONS = [
  {
    title: 'Top 10 customers by revenue',
    description: 'See who brings in the most value',
  },
  {
    title: 'Monthly signups this year',
    description: 'Check how fast your user base is growing',
  },
  {
    title: 'Average order value by region',
    description: 'Compare spending across regions',
  },
  {
    title: 'Churn rate last quarter',
    description: "See how well you're keeping customers",
  },
] as const

const MAX_VISIBLE_ROWS = 10
const MAX_CHART_POINTS = 50

function escapeCsvCell(value: unknown): string {
  let text: string
  if (value === null || value === undefined) {
    text = ''
  } else if (typeof value === 'object') {
    try {
      text = JSON.stringify(value) ?? ''
    } catch {
      text = String(value)
    }
  } else {
    text = String(value)
  }
  if (/[",\r\n]/.test(text)) {
    return `"${text.replace(/"/g, '""')}"`
  }
  return text
}

function buildCsv(columns: string[], rows: unknown[][]): string {
  const header = columns.map(escapeCsvCell).join(',')
  const body = rows.map((row) => row.map(escapeCsvCell).join(','))
  return [header, ...body].join('\r\n')
}

function downloadCsv(columns: string[], rows: unknown[][], filename: string): void {
  if (typeof URL.createObjectURL !== 'function') return
  const blob = new Blob([buildCsv(columns, rows)], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

function EmptyState({
  onSelect,
  disabled,
}: {
  onSelect: (question: string) => void
  disabled: boolean
}) {
  return (
    <div className="mx-auto flex max-w-2xl flex-col items-center py-10 text-center sm:py-16">
      <div className="mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-[#005F85]/20 bg-[#005F85]/10 text-[#005F85] shadow-xs">
        <MessageSquare className="h-7 w-7" aria-hidden="true" />
      </div>
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-[#1e293b] sm:text-3xl">
          Welcome to Clariva !!
        </h2>
        <p className="mx-auto mt-2 max-w-lg text-sm text-[#475569] sm:text-base">
          An analytics workspace that answers your data questions in plain English.
        </p>
      </div>
      <div className="mt-8 grid w-full gap-3 sm:grid-cols-2">
        {SUGGESTIONS.map(({ title, description }) => (
          <Button
            key={title}
            type="button"
            variant="outline"
            className="h-auto justify-between gap-3 rounded-2xl border-[#e2e8f0] px-4 py-3.5 text-left shadow-xs hover:border-[#005F85]/40 hover:bg-[#005F85]/5"
            onClick={() => onSelect(title)}
            disabled={disabled}
          >
            <span className="min-w-0">
              <span className="block text-sm font-semibold text-[#1e293b]">{title}</span>
              <span className="mt-0.5 block text-xs text-[#64748b]">{description}</span>
            </span>
            <ArrowRight className="h-4 w-4 shrink-0 text-[#cbd5e1]" aria-hidden="true" />
          </Button>
        ))}
      </div>
    </div>
  )
}

function UserMessageBubble({ content }: { content: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%] rounded-2xl rounded-tr-sm border border-[#005F85]/25 bg-[#005F85]/10 px-4 py-2.5 text-sm font-medium leading-relaxed text-[#1e293b] shadow-xs break-words whitespace-pre-wrap sm:text-[15px]">
        {content}
      </div>
    </div>
  )
}

function AssistantAvatar() {
  return (
    <div
      className="mt-0.5 hidden h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary sm:flex"
      aria-hidden="true"
    >
      <Sparkles className="h-4 w-4" />
    </div>
  )
}

function LoadingMessage() {
  return (
    <div className="flex justify-start gap-3" role="status" aria-live="polite">
      <AssistantAvatar />
      <Card className="w-full max-w-3xl">
        <CardContent className="space-y-3 p-4 sm:p-5">
          <div className="flex items-center gap-2 text-sm font-medium text-muted-foreground">
            <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
            Querying database...
          </div>
          <Skeleton className="h-4 w-3/4" />
          <Skeleton className="h-4 w-1/2" />
          <Skeleton className="h-24 w-full" />
        </CardContent>
      </Card>
    </div>
  )
}

function ErrorMessage({ content }: { content: string }) {
  return (
    <div className="flex justify-start gap-3">
      <AssistantAvatar />
      <Alert variant="destructive" className="max-w-3xl border-destructive/30 bg-card">
        <AlertCircle className="h-4 w-4" aria-hidden="true" />
        <AlertTitle>Could not answer that</AlertTitle>
        <AlertDescription>{content}</AlertDescription>
      </Alert>
    </div>
  )
}

const DEFAULT_CLARIFICATION_BUBBLE = 'Use defaults (Last 30 days · Revenue · Overall)'
const DEFAULTS_CLARIFICATION_ANSWERS: Record<string, string> = { __defaults: 'true' }

function buildHistory(messages: ChatMessage[]): AskHistoryTurn[] {
  const turns: AskHistoryTurn[] = []
  for (const message of messages) {
    if (message.role === 'user') {
      const content = message.content.trim()
      if (content) turns.push({ role: 'user', content })
      continue
    }
    const response = message.response
    if (!response) continue
    if ((response.type ?? 'answer') !== 'answer') continue
    const content = response.answer.trim()
    if (content) turns.push({ role: 'assistant', content })
  }
  return turns.slice(-12)
}

function ClarificationMessageCard({
  message,
  disabled,
  onResolve,
}: {
  message: ChatMessage
  disabled: boolean
  onResolve: (
    messageId: string,
    answers: Record<string, string>,
    skipped: boolean,
    bubbleText: string,
  ) => void
}) {
  const response = message.response as AskResponse
  const questions: AskClarificationQuestion[] = response.questions ?? []
  const [answers, setAnswers] = useState<Record<string, string>>(
    () => message.clarification?.answers ?? {},
  )
  const resolved = Boolean(message.clarification?.resolved)
  const skipped = Boolean(message.clarification?.skipped)
  const shownAnswers = resolved ? (message.clarification?.answers ?? answers) : answers

  const handleAnswerChange = (questionId: string, value: string) => {
    setAnswers((current) => ({ ...current, [questionId]: value }))
  }

  const handleSubmit = () => {
    const cleaned: Record<string, string> = {}
    for (const question of questions) {
      const value = (answers[question.id] ?? '').trim()
      if (value) cleaned[question.id] = value
    }
    const bubbleText = questions
      .map((question) => cleaned[question.id])
      .filter(Boolean)
      .join(' · ')
    onResolve(message.id, cleaned, false, bubbleText)
  }

  const handleSkip = () => {
    onResolve(message.id, DEFAULTS_CLARIFICATION_ANSWERS, true, DEFAULT_CLARIFICATION_BUBBLE)
  }

  return (
    <div className="flex justify-start gap-3">
      <AssistantAvatar />
      <ClarificationPrompt
        message={response.message || response.answer}
        questions={questions}
        answers={shownAnswers}
        resolved={resolved}
        skipped={skipped}
        disabled={disabled}
        onAnswerChange={handleAnswerChange}
        onSubmit={handleSubmit}
        onSkip={handleSkip}
      />
    </div>
  )
}

function AssistantMessageCard({
  message,
  onFeedback,
}: {
  message: ChatMessage
  onFeedback: (messageId: string, value: ChatFeedbackValue) => void
}) {
  const response = message.response as AskResponse
  const [sqlOpen, setSqlOpen] = useState(false)
  const [showAllRows, setShowAllRows] = useState(false)
  const [copiedSql, setCopiedSql] = useState(false)
  const [resultView, setResultView] = useState<'table' | 'chart'>('table')

  const chart = response.chart
  const chartData = useMemo(() => {
    if (!chart) return []
    const xIndex = response.columns.findIndex((column) => column === chart.x)
    const yIndex = response.columns.findIndex((column) => column === chart.y)
    if (xIndex === -1 || yIndex === -1) return []

    const points = response.rows
      .map((row) => {
        const rawX = row[xIndex]
        const rawY = row[yIndex]
        const numericY = typeof rawY === 'number' ? rawY : Number(rawY)
        return {
          x:
            typeof rawX === 'number'
              ? String(rawX)
              : formatResultValue(rawX, chart.x),
          rawX: rawX === null || rawX === undefined ? '' : String(rawX),
          y: numericY,
        }
      })
      .filter((point) => Number.isFinite(point.y))
      .slice(0, MAX_CHART_POINTS)

    if (points.length === 0) return []
    return chart.type === 'line'
      ? [...points].sort((left, right) => left.rawX.localeCompare(right.rawX))
      : points
  }, [chart, response.columns, response.rows])

  const visibleRows = showAllRows
    ? response.rows
    : response.rows.slice(0, MAX_VISIBLE_ROWS)
  const hasRows =
    response.columns.length > 0 &&
    response.rows.some((row) => row.some((cell) => cell !== null && cell !== undefined))
  const hasMoreRows = response.rows.length > MAX_VISIBLE_ROWS

  const handleCopySql = async () => {
    try {
      await navigator.clipboard?.writeText(response.sql)
      setCopiedSql(true)
    } catch {
      // Clipboard access may be unavailable; the SQL remains visible to copy manually.
    }
  }

  const handleDownloadCsv = () => {
    downloadCsv(response.columns, response.rows, 'clarivo-results.csv')
  }

  return (
    <div className="flex justify-start gap-3">
      <AssistantAvatar />
      <Card className="w-full max-w-3xl overflow-hidden">
        <CardContent className="space-y-4 p-4 sm:p-5">
          <p className="text-sm leading-relaxed text-foreground whitespace-pre-wrap">
            {response.answer}
          </p>

          {hasRows && (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="inline-flex rounded-lg border border-[#e2e8f0] bg-[#f1f5f9] p-0.5">
                  <button
                    type="button"
                    onClick={() => setResultView('table')}
                    className={cn(
                      'rounded-md px-3 py-1 text-xs font-medium transition-colors',
                      resultView === 'table'
                        ? 'bg-[#005F85] text-white shadow-sm'
                        : 'text-[#64748b] hover:text-[#1e293b]',
                    )}
                  >
                    Table
                  </button>
                  {chart && chartData.length > 0 && (
                    <button
                      type="button"
                      onClick={() => setResultView('chart')}
                      className={cn(
                        'rounded-md px-3 py-1 text-xs font-medium transition-colors',
                        resultView === 'chart'
                          ? 'bg-[#005F85] text-white shadow-sm'
                          : 'text-[#64748b] hover:text-[#1e293b]',
                      )}
                    >
                      Chart
                    </button>
                  )}
                </div>
                <div className="flex items-center gap-1.5">
                  {hasMoreRows && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      onClick={() => setShowAllRows((current) => !current)}
                    >
                      {showAllRows ? 'Show fewer' : 'Show all'}
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={handleDownloadCsv}
                  >
                    <Download className="h-3.5 w-3.5" aria-hidden="true" />
                    Download CSV
                  </Button>
                </div>
              </div>

              {resultView === 'table' && (
                <>
                  <div className="max-h-[420px] overflow-auto rounded-lg border border-border">
                    <Table>
                      <TableHeader className="sticky top-0 z-10">
                        <TableRow className="hover:bg-transparent">
                          {response.columns.map((column) => (
                            <TableHead key={column} className="whitespace-nowrap bg-[#f8fafc]">
                              {formatColumnLabel(column)}
                            </TableHead>
                          ))}
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {visibleRows.map((row, rowIndex) => (
                          <TableRow key={rowIndex}>
                            {response.columns.map((column, cellIndex) => {
                              const value = row[cellIndex]
                              return (
                                <TableCell
                                  key={`${column}-${cellIndex}`}
                                  className={cn(
                                    'whitespace-nowrap',
                                    typeof value === 'number' && 'text-right tabular-nums',
                                  )}
                                >
                                  {formatResultValue(value, column)}
                                </TableCell>
                              )
                            })}
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </div>
                  {hasMoreRows && !showAllRows && (
                <p className="text-xs text-muted-foreground">
                  Showing {formatNumber(MAX_VISIBLE_ROWS)} of{' '}
                  {formatNumber(response.rows.length)} rows
                </p>
                  )}
                </>
              )}
            </div>
          )}

          {resultView === 'chart' && chart && chartData.length > 0 && (
            <div className="rounded-lg border border-border p-3">
              <p className="mb-2 text-xs font-medium text-muted-foreground">
                {formatColumnLabel(chart.y)} by {formatColumnLabel(chart.x)}
              </p>
              {chart.type === 'line' ? (
                <LineChart
                  data={chartData}
                  xKey="x"
                  series={[{ key: 'y' }]}
                  config={{ y: { label: formatColumnLabel(chart.y), color: 'var(--chart-1)' } }}
                  className="h-[220px]"
                  showLegend={false}
                  yTickFormatter={(value) =>
                    isCurrencyColumn(chart.y)
                      ? formatCurrency(value, { compact: true })
                      : formatNumber(value, { notation: 'compact' })
                  }
                  valueFormatters={{ y: (value) => formatResultValue(value, chart.y) }}
                />
              ) : (
                <BarChart
                  data={chartData}
                  xKey="x"
                  dataKey="y"
                  config={{ y: { label: formatColumnLabel(chart.y), color: 'var(--chart-1)' } }}
                  className="h-[220px]"
                  showLegend={false}
                  yTickFormatter={(value) =>
                    isCurrencyColumn(chart.y)
                      ? formatCurrency(value, { compact: true })
                      : formatNumber(value, { notation: 'compact' })
                  }
                  valueFormatters={{ y: (value) => formatResultValue(value, chart.y) }}
                />
              )}
            </div>
          )}

          {response.sql && (
            <Collapsible open={sqlOpen} onOpenChange={setSqlOpen}>
              <div className="overflow-hidden rounded-lg border border-border">
                <div className="flex items-center justify-between gap-2 bg-muted/40 px-2 py-1.5">
                  <CollapsibleTrigger asChild>
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2 text-xs text-muted-foreground hover:text-foreground"
                    >
                      <Code2 className="h-3.5 w-3.5" aria-hidden="true" />
                      View SQL
                      <ChevronDown
                        className={cn(
                          'h-3.5 w-3.5 transition-transform',
                          sqlOpen && 'rotate-180',
                        )}
                        aria-hidden="true"
                      />
                    </Button>
                  </CollapsibleTrigger>
                  {sqlOpen && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      className="h-7 px-2 text-xs"
                      onClick={() => void handleCopySql()}
                      aria-label="Copy SQL"
                    >
                      {copiedSql ? (
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      {copiedSql ? 'Copied' : 'Copy'}
                    </Button>
                  )}
                </div>
                <CollapsibleContent>
                  <pre className="overflow-x-auto bg-muted/60 p-3 font-mono text-xs leading-relaxed text-foreground">
                    <code>{response.sql}</code>
                  </pre>
                </CollapsibleContent>
              </div>
            </Collapsible>
          )}

          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border pt-3">
            <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
              {response.verified && (
                <Badge variant="success">
                  <ShieldCheck className="h-3 w-3" aria-hidden="true" />
                  Verified from database
                </Badge>
              )}
              {response.sql && (
                <span className="tabular-nums">
                  {formatNumber(response.rowCount)}{' '}
                  {response.rowCount === 1 ? 'row' : 'rows'} ·{' '}
                  {formatDuration(response.durationMs)}
                </span>
              )}
            </div>
            <div className="flex items-center gap-1">
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className={cn(
                  'h-8 w-8 text-muted-foreground hover:text-foreground',
                  message.feedback === 'up' && 'bg-secondary text-foreground',
                )}
                aria-label="Thumbs up"
                aria-pressed={message.feedback === 'up'}
                onClick={() => onFeedback(message.id, 'up')}
              >
                <ThumbsUp className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="icon"
                className={cn(
                  'h-8 w-8 text-muted-foreground hover:text-foreground',
                  message.feedback === 'down' && 'bg-secondary text-foreground',
                )}
                aria-label="Thumbs down"
                aria-pressed={message.feedback === 'down'}
                onClick={() => onFeedback(message.id, 'down')}
              >
                <ThumbsDown className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

export default function AskPage() {
  const { user } = useUser()
  const userId = user?.id ?? ''
  const [searchParams, setSearchParams] = useSearchParams()
  const initialChatParam = searchParams.get('chat')
  const [currentChatId, setCurrentChatId] = useState(
    () => initialChatParam || createId('chat'),
  )
  const [messages, setMessages] = useState<ChatMessage[]>(() =>
    initialChatParam ? (getChat(initialChatParam, userId)?.messages ?? []) : [],
  )
  const [input, setInput] = useState('')
  const [isLoading, setIsLoading] = useState(false)
  const [activeDatabase, setActiveDatabase] = useState('production_db')
  const scrollRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const node = scrollRef.current
    if (!node) return
    node.scrollTop = node.scrollHeight
  }, [messages.length, isLoading])

  const persistChat = (chatId: string, nextMessages: ChatMessage[]) => {
    if (nextMessages.length === 0 || !userId) return
    const now = new Date().toISOString()
    const existing = getChat(chatId, userId)
    const firstQuestion =
      nextMessages.find((message) => message.role === 'user')?.content ?? 'New chat'
    saveChat(
      {
        id: chatId,
        title: existing?.title || makeChatTitle(firstQuestion),
        createdAt: existing?.createdAt || nextMessages[0]?.createdAt || now,
        updatedAt: now,
        messages: nextMessages,
      },
      userId,
    )
  }

  const sendQuestion = async (rawQuestion: string) => {
    const question = rawQuestion.trim()
    if (!question || isLoading) return

    const userMessage: ChatMessage = {
      id: createId('msg'),
      role: 'user',
      content: question,
      createdAt: new Date().toISOString(),
    }
    const nextWithUser = [...messages, userMessage]
    const history = buildHistory(messages)
    setMessages(nextWithUser)
    setInput('')
    persistChat(currentChatId, nextWithUser)
    setIsLoading(true)

    try {
      const response = await askQuestion(question, currentChatId, { history })
      const assistantMessage: ChatMessage = {
        id: createId('msg'),
        role: 'assistant',
        content: response.answer,
        response,
        error: null,
        feedback: null,
        createdAt: new Date().toISOString(),
      }
      const next = [...nextWithUser, assistantMessage]
      setMessages(next)
      persistChat(currentChatId, next)
    } catch (error) {
      const friendlyMessage =
        error instanceof AskApiError
          ? error.message
          : 'I could not find that in your data. Try rephrasing.'
      const errorMessage: ChatMessage = {
        id: createId('msg'),
        role: 'assistant',
        content: '',
        error: friendlyMessage,
        createdAt: new Date().toISOString(),
      }
      const next = [...nextWithUser, errorMessage]
      setMessages(next)
      persistChat(currentChatId, next)
    } finally {
      setIsLoading(false)
    }
  }

  const handleClarificationResolve = async (
    clarificationMessageId: string,
    clarificationAnswers: Record<string, string>,
    skipped: boolean,
    bubbleText: string,
  ) => {
    if (isLoading) return
    const clarificationIndex = messages.findIndex(
      (message) => message.id === clarificationMessageId,
    )
    if (clarificationIndex === -1) return
    let originalQuestion = ''
    for (let index = clarificationIndex - 1; index >= 0; index -= 1) {
      const candidate = messages[index]
      if (candidate.role === 'user') {
        originalQuestion = candidate.content.trim()
        break
      }
    }
    if (!originalQuestion) return

    const history = buildHistory(messages.slice(0, clarificationIndex))
    const resolvedMessages = messages.map((message) =>
      message.id === clarificationMessageId
        ? {
            ...message,
            clarification: {
              answers: clarificationAnswers,
              resolved: true,
              skipped,
            },
          }
        : message,
    )
    const clarificationUserMessage: ChatMessage = {
      id: createId('msg'),
      role: 'user',
      content: bubbleText,
      createdAt: new Date().toISOString(),
    }
    const nextWithUser = [...resolvedMessages, clarificationUserMessage]
    setMessages(nextWithUser)
    persistChat(currentChatId, nextWithUser)
    setIsLoading(true)

    try {
      const response = await askQuestion(originalQuestion, currentChatId, {
        clarificationAnswers,
        history,
      })
      const assistantMessage: ChatMessage = {
        id: createId('msg'),
        role: 'assistant',
        content: response.answer,
        response,
        error: null,
        feedback: null,
        createdAt: new Date().toISOString(),
      }
      const next = [...nextWithUser, assistantMessage]
      setMessages(next)
      persistChat(currentChatId, next)
    } catch (error) {
      const friendlyMessage =
        error instanceof AskApiError
          ? error.message
          : 'I could not find that in your data. Try rephrasing.'
      const errorMessage: ChatMessage = {
        id: createId('msg'),
        role: 'assistant',
        content: '',
        error: friendlyMessage,
        createdAt: new Date().toISOString(),
      }
      const next = [...nextWithUser, errorMessage]
      setMessages(next)
      persistChat(currentChatId, next)
    } finally {
      setIsLoading(false)
    }
  }

  const handleNewChat = () => {
    if (isLoading) return
    setCurrentChatId(createId('chat'))
    setMessages([])
    setInput('')
    setSearchParams({}, { replace: true })
  }

  const handleFeedback = (messageId: string, value: ChatFeedbackValue) => {
    const next = messages.map((message) =>
      message.id === messageId
        ? { ...message, feedback: message.feedback === value ? null : value }
        : message,
    )
    setMessages(next)
    persistChat(currentChatId, next)
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault()
      if (!isLoading && input.trim()) {
        void sendQuestion(input)
      }
    }
  }

  return (
    <div className="flex h-full min-h-0 flex-col bg-background">
      <div className="h-16 shrink-0 border-b border-[#e2e8f0] bg-white/95">
        <div className="flex h-full items-center justify-between px-4 sm:px-6">
          <h1 className="text-base font-bold tracking-tight text-[#1e293b] sm:text-lg">
            Ask your data
          </h1>
          <div className="flex items-center gap-2">
            {messages.length > 0 && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleNewChat}
                disabled={isLoading}
                className="text-[#64748b]"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                <span className="hidden sm:inline">New</span>
              </Button>
            )}
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  type="button"
                  variant="outline"
                  className="h-9 rounded-full border-[#e2e8f0] bg-[#f8fafc] px-3.5 text-xs font-medium text-[#1e293b] shadow-none sm:text-sm"
                >
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  <span className="font-mono text-xs sm:text-[13px]">{activeDatabase}</span>
                  <ChevronDown className="h-3.5 w-3.5 text-[#94a3b8]" aria-hidden="true" />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56 rounded-xl">
                <DropdownMenuLabel className="text-[11px] uppercase tracking-wider text-[#94a3b8]">
                  Select Database
                </DropdownMenuLabel>
                {[
                  ['production_db', 'PostgreSQL • 24 tables'],
                  ['analytics_warehouse', 'BigQuery • 42 tables'],
                  ['sales_crm', 'Snowflake • 18 tables'],
                ].map(([name, detail]) => (
                  <DropdownMenuItem
                    key={name}
                    onSelect={() => setActiveDatabase(name)}
                    className="flex-col items-start"
                  >
                    <span className="flex items-center gap-1.5 font-mono text-xs font-semibold">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                      {name}
                    </span>
                    <span className="pl-3 text-[11px] text-[#64748b]">{detail}</span>
                  </DropdownMenuItem>
                ))}
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </div>
      </div>

      <div ref={scrollRef} className="min-h-0 flex-1 overflow-y-auto">
        <div className="mx-auto w-full max-w-4xl space-y-6 px-4 py-6 sm:px-6">
          {messages.length === 0 && !isLoading ? (
            <EmptyState
              onSelect={(question) => void sendQuestion(question)}
              disabled={isLoading}
            />
          ) : (
            messages.map((message) => {
              if (message.role === 'user') {
                return <UserMessageBubble key={message.id} content={message.content} />
              }
              if (message.error) {
                return <ErrorMessage key={message.id} content={message.error} />
              }
              if (message.response) {
                const responseType = message.response.type ?? 'answer'
                if (
                  responseType === 'clarification' &&
                  (message.response.questions?.length ?? 0) > 0
                ) {
                  return (
                    <ClarificationMessageCard
                      key={message.id}
                      message={message}
                      disabled={isLoading}
                      onResolve={handleClarificationResolve}
                    />
                  )
                }
                return (
                  <AssistantMessageCard
                    key={message.id}
                    message={message}
                    onFeedback={handleFeedback}
                  />
                )
              }
              return null
            })
          )}
          {isLoading && <LoadingMessage />}
        </div>
      </div>

      <div className="sticky bottom-0 shrink-0 bg-gradient-to-t from-[#f8fafc] via-[#f8fafc] to-transparent px-4 pb-4 pt-2 sm:px-6 sm:pb-5">
        <div className="mx-auto w-full max-w-4xl">
          <div className="mb-1.5 flex items-center justify-between px-1">
            <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-[#64748b]">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
              Querying <span className="font-mono font-semibold text-[#1e293b]">{activeDatabase}</span>
            </span>
            <span className="hidden text-[11px] text-[#94a3b8] sm:inline">
              Press <kbd className="rounded border border-[#e2e8f0] bg-white px-1.5 py-0.5 font-mono text-[10px]">Enter</kbd> to send
            </span>
          </div>
          <form
            className="flex items-center gap-2 rounded-2xl border border-[#e2e8f0] bg-white p-2 pl-3.5 shadow-xs transition-all focus-within:border-[#005F85] focus-within:ring-4 focus-within:ring-[#005F85]/15"
            onSubmit={(event) => {
              event.preventDefault()
              void sendQuestion(input)
            }}
          >
            <Database className="h-5 w-5 shrink-0 text-[#94a3b8]" aria-hidden="true" />
            <Textarea
              value={input}
              onChange={(event) => setInput(event.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Ask a question about your data in plain English..."
              aria-label="Ask a question"
              rows={1}
              disabled={isLoading}
              className="max-h-40 min-h-[40px] flex-1 resize-none border-0 bg-transparent px-0 py-2 text-[15px] shadow-none placeholder:text-[#94a3b8] focus-visible:ring-0"
            />
            <Button
              type="submit"
              size="default"
              className="h-10 shrink-0 rounded-xl bg-[#005F85] px-4 hover:bg-[#004D6B]"
              disabled={isLoading || !input.trim()}
            >
              {isLoading ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Send className="h-4 w-4" aria-hidden="true" />
              )}
              <span className="hidden sm:inline">Ask</span>
            </Button>
          </form>
        </div>
      </div>
    </div>
  )
}
