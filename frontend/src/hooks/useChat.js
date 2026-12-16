import { useRef, useState } from 'react'
import * as api from '../api/client'
import { createUuid } from '../lib/ids'
import {
  historyToMessages,
  makeConversationTitle,
  responseToAssistantMessage,
} from '../lib/normalize'

function friendlyMessage(error) {
  if (error instanceof api.ApiError && error.message) return error.message
  return 'Something went wrong. Please try again.'
}

function deactivateClarification(message) {
  return message.kind === 'clarification' && message.clarificationActive
    ? { ...message, clarificationActive: false }
    : message
}

function makeUserMessage(content, id) {
  return {
    id,
    role: 'user',
    kind: 'text',
    content,
    createdAt: new Date().toISOString(),
    questions: [],
    clarificationActive: false,
    assumptions: [],
  }
}

function withQuestionAnswer(questions, questionId, answer) {
  return questions.map((question) =>
    question.id === questionId ? { ...question, answer } : question,
  )
}

export function useChat({ rememberConversation, touchConversation }) {
  const [conversationId, setConversationId] = useState(null)
  const [messages, setMessages] = useState([])
  const [isSending, setIsSending] = useState(false)
  const [isLoadingHistory, setIsLoadingHistory] = useState(false)
  const [error, setError] = useState(null)

  const conversationIdRef = useRef(null)
  const isSendingRef = useRef(false)
  const loadTokenRef = useRef(0)

  function setActiveConversation(id) {
    conversationIdRef.current = id
    setConversationId(id)
  }

  function setSending(value) {
    isSendingRef.current = value
    setIsSending(value)
  }

  function applyResponse(response) {
    const assistantMessage = responseToAssistantMessage(response)
    setMessages((prev) => [...prev.map(deactivateClarification), assistantMessage])
  }

  async function deliverMessage({ text, requestId }) {
    setSending(true)
    setError(null)
    try {
      let convId = conversationIdRef.current
      if (!convId) {
        const created = await api.createConversation({ title: makeConversationTitle(text) })
        convId = created.conversation_id
        setActiveConversation(convId)
        rememberConversation({
          id: convId,
          title: created.title || makeConversationTitle(text),
          createdAt: created.created_at,
          updatedAt: new Date().toISOString(),
        })
      }
      const response = await api.sendMessage(convId, text, { requestId })
      applyResponse(response)
      touchConversation(convId)
    } catch (err) {
      console.error('Clarivo: failed to send message', err)
      setError({
        message: friendlyMessage(err),
        retry: () => deliverMessage({ text, requestId }),
      })
    } finally {
      setSending(false)
    }
  }

  async function deliverClarification({ convId, answers, requestId }) {
    setSending(true)
    setError(null)
    try {
      const response = await api.resolveClarifications(convId, answers, { requestId })
      applyResponse(response)
      touchConversation(convId)
    } catch (err) {
      console.error('Clarivo: failed to submit clarification answers', err)
      setError({
        message: friendlyMessage(err),
        retry: () => deliverClarification({ convId, answers, requestId }),
      })
    } finally {
      setSending(false)
    }
  }

  function submitClarification(message, answeredQuestions) {
    const convId = conversationIdRef.current
    if (!convId) return

    const answers = answeredQuestions.map((question) => {
      if (question.answer.customInput != null) {
        return { question_id: question.id, custom_input: question.answer.customInput }
      }
      return { question_id: question.id, selected_option: question.answer.selectedOption }
    })
    const displayText = answeredQuestions
      .map((question) => question.answer.customInput ?? question.answer.selectedOption)
      .join(' · ')

    const requestId = createUuid()
    const userMessage = makeUserMessage(displayText, `user-${requestId}`)

    setMessages((prev) => [
      ...prev.map((item) =>
        item.id === message.id
          ? { ...item, clarificationActive: false, questions: answeredQuestions }
          : deactivateClarification(item),
      ),
      userMessage,
    ])
    setError(null)
    deliverClarification({ convId, answers, requestId })
  }

  function recordAnswer(messageId, questionId, answer) {
    const message = messages.find((item) => item.id === messageId)
    if (!message || !message.clarificationActive) return
    const question = message.questions.find((item) => item.id === questionId)
    if (!question || question.answer) return

    const updatedQuestions = withQuestionAnswer(message.questions, questionId, answer)
    if (updatedQuestions.every((item) => item.answer)) {
      submitClarification(message, updatedQuestions)
      return
    }
    setMessages((prev) =>
      prev.map((item) => (item.id === messageId ? { ...item, questions: updatedQuestions } : item)),
    )
  }

  function answerOption(messageId, questionId, option) {
    if (isSendingRef.current) return
    recordAnswer(messageId, questionId, { selectedOption: option, customInput: null })
  }

  function answerCustom(messageId, questionId, rawText) {
    const text = String(rawText ?? '').trim()
    if (!text || isSendingRef.current) return
    const message = messages.find((item) => item.id === messageId)
    if (!message || !message.clarificationActive) return
    const question = message.questions.find((item) => item.id === questionId)
    if (!question || question.answer || question.allowCustomInput === false) return
    recordAnswer(messageId, questionId, { selectedOption: null, customInput: text })
  }

  function sendMessage(rawText) {
    const text = String(rawText ?? '').trim()
    if (!text || isSendingRef.current || isLoadingHistory) return

    // If a clarification is waiting, typed text answers the next open question.
    const activeClarification = messages.find(
      (item) => item.kind === 'clarification' && item.clarificationActive,
    )
    if (activeClarification) {
      const nextQuestion = activeClarification.questions.find((item) => !item.answer)
      if (nextQuestion && nextQuestion.allowCustomInput !== false) {
        answerCustom(activeClarification.id, nextQuestion.id, text)
      }
      return
    }

    const requestId = createUuid()
    const userMessage = makeUserMessage(text, `user-${requestId}`)
    setMessages((prev) => [...prev.map(deactivateClarification), userMessage])
    setError(null)
    deliverMessage({ text, requestId })
  }

  async function openConversation(id) {
    if (!id || isSendingRef.current) return
    const token = ++loadTokenRef.current
    setActiveConversation(id)
    setMessages([])
    setError(null)
    setIsLoadingHistory(true)
    try {
      const history = await api.getConversationHistory(id)
      if (token !== loadTokenRef.current) return
      setMessages(historyToMessages(history))
      if (history.title) rememberConversation({ id, title: history.title })
    } catch (err) {
      if (token !== loadTokenRef.current) return
      console.error('Clarivo: failed to load conversation history', err)
      setActiveConversation(null)
      setError({
        message: friendlyMessage(err),
        retry: () => openConversation(id),
      })
    } finally {
      if (token === loadTokenRef.current) setIsLoadingHistory(false)
    }
  }

  function startNewConversation() {
    if (isSendingRef.current) return
    loadTokenRef.current += 1
    setActiveConversation(null)
    setMessages([])
    setError(null)
    setIsLoadingHistory(false)
  }

  return {
    conversationId,
    messages,
    isSending,
    isLoadingHistory,
    error,
    sendMessage,
    answerOption,
    answerCustom,
    openConversation,
    startNewConversation,
  }
}
