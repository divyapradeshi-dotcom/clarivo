interface ClerkApiIssue {
  code?: string
  longMessage?: string
  message?: string
}

const PROTECT_CHECK_EXECUTION_FAILED_MESSAGE =
  'Security verification did not finish. Please try again and tick "Verify you are human" when the prompt appears.'
const PROTECT_CHECK_SCRIPT_LOAD_FAILED_MESSAGE =
  "We couldn't load the security verification. Check your browser settings or try another browser, then try again."

const FRIENDLY_ERROR_MESSAGES: Record<string, string> = {
  protect_check_execution_failed: PROTECT_CHECK_EXECUTION_FAILED_MESSAGE,
  protect_check_script_load_failed: PROTECT_CHECK_SCRIPT_LOAD_FAILED_MESSAGE,
  captcha_script_failed_to_load: PROTECT_CHECK_SCRIPT_LOAD_FAILED_MESSAGE,
}

function friendlyMessageForCode(code: string | undefined): string | null {
  if (!code) return null
  return FRIENDLY_ERROR_MESSAGES[code] ?? null
}

function friendlyMessageForText(message: string): string | null {
  for (const [code, friendly] of Object.entries(FRIENDLY_ERROR_MESSAGES)) {
    if (message.includes(code)) return friendly
  }
  if (/protect check script execution failed|protect check script load failed|turnstile widget error/i.test(message)) {
    return PROTECT_CHECK_EXECUTION_FAILED_MESSAGE
  }
  return null
}

export function getClerkErrorMessage(
  error: unknown,
  fallback = 'Something went wrong. Please try again.',
): string {
  if (!error || typeof error !== 'object') return fallback
  const candidate = error as ClerkApiIssue & { errors?: ClerkApiIssue[] }
  const firstIssue = Array.isArray(candidate.errors) ? candidate.errors[0] : undefined
  const code = firstIssue?.code ?? candidate.code
  const mappedByCode = friendlyMessageForCode(code)
  if (mappedByCode) return mappedByCode

  const messages = [
    firstIssue?.longMessage,
    firstIssue?.message,
    candidate.longMessage,
    candidate.message,
  ]
  for (const message of messages) {
    if (!message) continue
    return friendlyMessageForText(message) ?? message
  }
  return fallback
}

export function getClerkGlobalErrorMessage(issues: unknown): string | null {
  if (!Array.isArray(issues) || issues.length === 0) return null
  return getClerkErrorMessage(issues[0])
}
