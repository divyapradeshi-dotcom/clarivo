import { describe, expect, it } from 'vitest'
import { getClerkErrorMessage, getClerkGlobalErrorMessage } from './clerk'

describe('getClerkErrorMessage', () => {
  it('maps a nested protect check execution failure to a friendly message', () => {
    const error = {
      errors: [
        {
          code: 'protect_check_execution_failed',
          message: 'Clerk: Protect check script execution failed: turnstile widget error',
        },
      ],
    }

    expect(getClerkErrorMessage(error)).toContain('Verify you are human')
  })

  it('maps a protect check script load failure by code', () => {
    expect(getClerkErrorMessage({ code: 'protect_check_script_load_failed' })).toContain(
      'security verification',
    )
  })

  it('maps a raw protect check message when no code is provided', () => {
    const error = new Error(
      'Clerk: Protect check script execution failed: turnstile widget error (code="protect_check_execution_failed")',
    )

    expect(getClerkErrorMessage(error)).toContain('Verify you are human')
    expect(getClerkErrorMessage(error)).not.toContain('turnstile widget error')
  })

  it('preserves normal Clerk error messages', () => {
    expect(
      getClerkErrorMessage({
        errors: [{ code: 'form_password_incorrect', longMessage: 'Password is incorrect.' }],
      }),
    ).toBe('Password is incorrect.')
  })

  it('returns the fallback for unknown errors', () => {
    expect(getClerkErrorMessage(null)).toBe('Something went wrong. Please try again.')
    expect(getClerkErrorMessage({}, 'Custom fallback')).toBe('Custom fallback')
  })

  it('extracts and maps global Clerk errors', () => {
    expect(getClerkGlobalErrorMessage(undefined)).toBeNull()
    expect(
      getClerkGlobalErrorMessage([
        { code: 'protect_check_execution_failed', message: 'Clerk: failed' },
      ]),
    ).toContain('Verify you are human')
  })
})
