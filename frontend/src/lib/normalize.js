import { createUuid } from './ids'
import { humanizeField, inferUnitFromColumnName } from '../utils/format'

/**
 * History metadata only stores `result_preview.chart_type` (not the full chart config).
 * A single-row KPI can be rebuilt exactly from the saved columns + sample row; other
 * chart types fall back to the table because history only keeps a small row sample.
 */
function reconstructHistoryChart(preview, columns, rows, title) {
  if (preview?.chart_type !== 'kpi') return null
  const safeColumns = Array.isArray(columns) ? columns : []
  const safeRows = Array.isArray(rows) ? rows : []
  if (safeColumns.length !== 1 || safeRows.length !== 1) return null
  const column = safeColumns[0]
  if (!column || column.data_type !== 'numeric') return null
  const value = safeRows[0]?.[column.name]
  if (typeof value !== 'number' || !Number.isFinite(value)) return null
  return {
    chart_type: 'kpi',
    title: title || column.name,
    x_field: null,
    y_fields: [column.name],
    series: [],
    kpi: {
      label: humanizeField(column.name),
      value,
      unit: inferUnitFromColumnName(column.name),
    },
  }
}

export function makeConversationTitle(text) {
  const clean = String(text ?? '')
    .replace(/\s+/g, ' ')
    .trim()
  if (!clean) return 'New conversation'
  return clean.length > 48 ? `${clean.slice(0, 47).trimEnd()}…` : clean
}

function toStoredAnswer(value) {
  if (value == null) return null
  if (typeof value === 'string') {
    const trimmed = value.trim()
    return trimmed ? { selectedOption: trimmed, customInput: null } : null
  }
  if (typeof value === 'object') {
    const custom =
      typeof value.custom_input === 'string' && value.custom_input.trim()
        ? value.custom_input.trim()
        : null
    const selected =
      typeof value.selected_option === 'string' && value.selected_option.trim()
        ? value.selected_option.trim()
        : null
    const resolved =
      typeof value.resolved_value === 'string' && value.resolved_value.trim()
        ? value.resolved_value.trim()
        : null
    if (custom || selected) return { selectedOption: selected, customInput: custom }
    if (resolved) return { selectedOption: null, customInput: resolved }
  }
  return null
}

function questionFromPending(question) {
  return {
    id: question.id,
    question: question.question,
    options: Array.isArray(question.options) ? question.options.map(String) : [],
    default: question.default ?? null,
    allowCustomInput: question.allow_custom_input !== false,
    category: question.category ?? null,
    answer: null,
  }
}

function safeErrorMessage(response) {
  const candidate = response.error || response.assistant_response
  return typeof candidate === 'string' && candidate.trim()
    ? candidate.trim()
    : 'Something went wrong while processing your request. Please try again.'
}

/**
 * Convert a live ConversationMessageResponse into an assistant UI message.
 * Handles the three real response types: "result", "clarification", "error".
 */
export function responseToAssistantMessage(response) {
  const base = {
    id: `assistant-${createUuid()}`,
    role: 'assistant',
    content: typeof response.assistant_response === 'string' ? response.assistant_response : '',
    createdAt: new Date().toISOString(),
    questions: [],
    clarificationActive: false,
    assumptions: [],
    sql: null,
    result: null,
    chart: null,
    fromHistory: false,
  }

  if (response.type === 'clarification') {
    const questions = (Array.isArray(response.pending_clarification)
      ? response.pending_clarification
      : []
    )
      .filter((question) => question && question.id)
      .map(questionFromPending)
    return {
      ...base,
      kind: 'clarification',
      content: base.content || 'Please clarify a few details before I continue.',
      questions,
      clarificationActive: questions.length > 0,
    }
  }

  if (response.type === 'error') {
    return { ...base, kind: 'error', content: safeErrorMessage(response) }
  }

  if (response.result || response.sql) {
    const summary = response.summary || base.content
    return {
      ...base,
      kind: 'result',
      content: base.content,
      summary,
      sql: response.sql || null,
      assumptions: Array.isArray(response.assumptions) ? response.assumptions.map(String) : [],
      result: response.result || null,
      chart:
        response.chart && typeof response.chart === 'object' && !Array.isArray(response.chart)
          ? response.chart
          : null,
    }
  }

  return { ...base, kind: 'text' }
}

/**
 * Convert a ConversationHistoryResponse into UI messages.
 * Results are rebuilt from the persisted `result_preview` (first 5 sample rows) and
 * clarification cards are rebuilt from `clarification_history` + `pending_clarification`.
 */
export function historyToMessages(history) {
  const rawMessages = Array.isArray(history?.messages) ? history.messages : []
  const records = Array.isArray(history?.clarification_history)
    ? history.clarification_history
    : []
  const recordByQuestionId = new Map()
  for (const record of records) {
    if (record && record.question_id) recordByQuestionId.set(record.question_id, record)
  }

  const pendingQuestions = (Array.isArray(history?.pending_clarification)
    ? history.pending_clarification
    : []
  ).filter((question) => question && question.id)
  const pendingById = new Map(pendingQuestions.map((question) => [question.id, question]))
  const stateNeedsClarification = history?.state === 'NEEDS_CLARIFICATION'
  const matchedPendingIds = new Set()
  const messages = []

  for (const raw of rawMessages) {
    if (!raw) continue
    const meta = raw.metadata && typeof raw.metadata === 'object' ? raw.metadata : {}
    const createdAt = raw.created_at ?? null
    const id = raw.id || `message-${createUuid()}`
    const content = typeof raw.content === 'string' ? raw.content : String(raw.content ?? '')

    if (raw.role === 'user') {
      messages.push({
        id,
        role: 'user',
        kind: 'text',
        content,
        createdAt,
        questions: [],
        clarificationActive: false,
        assumptions: [],
      })
      continue
    }

    if (raw.message_type === 'clarification') {
      const ids = Array.isArray(meta.question_ids) ? meta.question_ids : []
      const questions = []
      const seen = new Set()

      for (const questionId of ids) {
        if (seen.has(questionId)) continue
        seen.add(questionId)
        const pending = pendingById.get(questionId)
        const record = recordByQuestionId.get(questionId)
        if (pending) matchedPendingIds.add(questionId)
        if (!pending && !record) continue
        const options = pending?.options ?? record?.options ?? []
        questions.push({
          id: questionId,
          question: pending?.question || record?.question_text || 'Please clarify',
          options: Array.isArray(options) ? options.map(String) : [],
          default: pending?.default ?? null,
          allowCustomInput: pending ? pending.allow_custom_input !== false : true,
          category: pending?.category ?? null,
          answer:
            record && record.status === 'answered' ? toStoredAnswer(record.selected_answer) : null,
        })
      }

      if (questions.length === 0 && pendingQuestions.length > 0) {
        for (const pending of pendingQuestions) {
          if (matchedPendingIds.has(pending.id)) continue
          matchedPendingIds.add(pending.id)
          questions.push(questionFromPending(pending))
        }
      }

      const everyQuestionPending =
        stateNeedsClarification &&
        questions.length > 0 &&
        questions.every((question) => pendingById.has(question.id))
      const anyAnswered = questions.some((question) => question.answer)

      messages.push({
        id,
        role: 'assistant',
        kind: 'clarification',
        content,
        createdAt,
        questions,
        clarificationActive: everyQuestionPending && !anyAnswered,
        assumptions: [],
      })
      continue
    }

    if (raw.message_type === 'system') {
      messages.push({
        id,
        role: 'assistant',
        kind: meta.error_type ? 'error' : 'system',
        content: meta.error_type
          ? content || 'Something went wrong while processing your request. Please try again.'
          : content,
        createdAt,
        questions: [],
        clarificationActive: false,
        assumptions: [],
      })
      continue
    }

    if (meta.sql || meta.result_preview) {
      const preview =
        meta.result_preview && typeof meta.result_preview === 'object' ? meta.result_preview : {}
      const columns = Array.isArray(preview.columns) ? preview.columns : []
      const rows = Array.isArray(preview.sample_rows) ? preview.sample_rows : []
      messages.push({
        id,
        role: 'assistant',
        kind: 'result',
        content,
        summary: content,
        createdAt,
        questions: [],
        clarificationActive: false,
        sql: typeof meta.sql === 'string' ? meta.sql : null,
        assumptions: Array.isArray(meta.assumptions) ? meta.assumptions.map(String) : [],
        fromHistory: true,
        chart: reconstructHistoryChart(preview, columns, rows, content),
        result: {
          columns,
          rows,
          row_count: typeof preview.row_count === 'number' ? preview.row_count : rows.length,
          truncated: Boolean(preview.truncated),
        },
      })
      continue
    }

    messages.push({
      id,
      role: 'assistant',
      kind: 'text',
      content,
      createdAt,
      questions: [],
      clarificationActive: false,
      assumptions: [],
    })
  }

  const leftoverPending = pendingQuestions.filter(
    (question) => !matchedPendingIds.has(question.id),
  )
  if (stateNeedsClarification && leftoverPending.length > 0) {
    messages.push({
      id: `assistant-pending-${createUuid()}`,
      role: 'assistant',
      kind: 'clarification',
      content: 'Please clarify the following before I proceed:',
      createdAt: null,
      questions: leftoverPending.map(questionFromPending),
      clarificationActive: true,
      assumptions: [],
    })
  }

  return messages
}
