export interface ConversationSummary {
  id: string
  title: string
  createdAt: string
  updatedAt: string
}

export interface ClarificationAnswer {
  selectedOption?: string
  customInput?: string
}

export interface ClarificationQuestion {
  id: string
  question: string
  options?: string[]
  allowCustomInput?: boolean
  answer?: ClarificationAnswer
}

export interface ResultColumn {
  name: string
  data_type?: string
}

export interface QueryResult {
  columns: ResultColumn[]
  rows: Array<Record<string, unknown>>
  row_count?: number
  truncated?: boolean
}

export interface ChartKpi {
  label?: string
  value: number | string | null
  unit?: string | null
}

export interface ChartSpec {
  chart_type?: 'line' | 'bar' | 'kpi' | 'table' | string
  title?: string
  x_field?: string
  y_fields?: string[]
  kpis?: ChartKpi[]
  kpi?: ChartKpi
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant' | 'system'
  kind: 'text' | 'result' | 'clarification' | 'error' | 'system'
  content?: string
  summary?: string
  assumptions?: string[]
  result?: QueryResult | null
  chart?: ChartSpec | null
  sql?: string | null
  tablesUsed?: string[]
  fromHistory?: boolean
  createdAt?: string
  questions?: ClarificationQuestion[]
  clarificationActive?: boolean
}
