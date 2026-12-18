import { useCallback, useState, type ReactNode } from 'react'
import { useSignIn } from '@clerk/react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useLocation, useNavigate, type NavigateFunction } from 'react-router-dom'
import { ArrowLeft, Loader2 } from 'lucide-react'
import { z } from 'zod'
import AuthShell, {
  AuthFieldError,
  AuthFormError,
  PasswordInput,
} from '@/components/auth-shell'
import type { RedirectLocationState } from '@/components/protected-route'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { getClerkErrorMessage, getClerkGlobalErrorMessage } from '@/lib/clerk'

type SignInResource = ReturnType<typeof useSignIn>['signIn']

type AuthStep = 'sign-in' | 'forgot-email' | 'forgot-code' | 'forgot-password' | 'mfa'

const emailSchema = z
  .string()
  .trim()
  .min(1, 'Email address is required.')
  .email('Enter a valid email address.')

const signInSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, 'Enter your password.'),
})

const forgotEmailSchema = z.object({ email: emailSchema })

const codeSchema = z.object({
  code: z
    .string()
    .trim()
    .min(1, 'Enter the verification code.')
    .min(6, 'Enter the 6-digit verification code.'),
})

const forgotPasswordSchema = z
  .object({
    password: z.string().min(8, 'Password must be at least 8 characters.'),
    confirmPassword: z.string().min(1, 'Confirm your new password.'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  })

type SignInValues = z.infer<typeof signInSchema>
type ForgotEmailValues = z.infer<typeof forgotEmailSchema>
type CodeValues = z.infer<typeof codeSchema>
type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>

function useAfterAuthDestination(): string {
  const location = useLocation()
  const state = location.state as RedirectLocationState | null
  const from = state?.from
  if (typeof from === 'string' && from.startsWith('/') && !from.startsWith('//')) {
    return from
  }
  return '/home'
}

async function finalizeSignInAttempt(
  signIn: SignInResource,
  navigate: NavigateFunction,
  destination: string,
): Promise<void> {
  const { error } = await signIn.finalize({
    navigate: ({ decorateUrl }) => {
      const url = decorateUrl(destination)
      if (url.startsWith('http')) {
        window.location.href = url
      } else {
        navigate(url, { replace: true })
      }
    },
  })
  if (error) throw error
}

function useFinalizeSignIn() {
  const { signIn } = useSignIn()
  const navigate = useNavigate()
  const destination = useAfterAuthDestination()

  return useCallback(async () => {
    await finalizeSignInAttempt(signIn, navigate, destination)
  }, [destination, navigate, signIn])
}

function SubmitButton({
  loading,
  children,
  loadingLabel,
}: {
  loading: boolean
  children: ReactNode
  loadingLabel: string
}) {
  return (
    <Button
      type="submit"
      disabled={loading}
      className="h-11 w-full rounded-md bg-auth-accent text-sm font-medium text-auth-accent-foreground shadow-none hover:bg-auth-accent/90"
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {loading ? loadingLabel : children}
    </Button>
  )
}

function SignInStep({
  initialEmail,
  onEmailChange,
  onForgotPassword,
  onMfa,
}: {
  initialEmail: string
  onEmailChange: (email: string) => void
  onForgotPassword: (email: string) => void
  onMfa: (email: string) => void
}) {
  const { signIn, errors, fetchStatus } = useSignIn()
  const finalize = useFinalizeSignIn()
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [remember, setRemember] = useState(true)

  const form = useForm<SignInValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: initialEmail, password: '' },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const emailError =
    form.formState.errors.email?.message ?? errors.fields.identifier?.message
  const passwordError =
    form.formState.errors.password?.message ?? errors.fields.password?.message
  const hookGlobalError = getClerkGlobalErrorMessage(errors.global)

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setSubmitting(true)
    try {
      onEmailChange(values.email)
      const { error } = await signIn.password({
        emailAddress: values.email,
        password: values.password,
      })
      if (error) {
        setFormError(getClerkErrorMessage(error))
        return
      }

      if (signIn.status === 'complete') {
        await finalize()
        return
      }

      if (signIn.status === 'needs_second_factor' || signIn.status === 'needs_client_trust') {
        const hasEmailCode = signIn.supportedSecondFactors.some(
          (factor) => factor.strategy === 'email_code',
        )
        if (signIn.status === 'needs_second_factor' && !hasEmailCode) {
          setFormError(
            'Two-factor authentication is required, but email code verification is not enabled for this account.',
          )
          return
        }
        const { error: sendError } = await signIn.mfa.sendEmailCode()
        if (sendError) {
          setFormError(getClerkErrorMessage(sendError))
          return
        }
        onMfa(values.email)
        return
      }

      setFormError('Sign-in could not be completed. Please try again.')
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  const handleForgotPassword = async () => {
    const email = form.getValues('email')
    await signIn.reset()
    onForgotPassword(email)
  }

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          Welcome to Clarivo !!
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          An analytics workspace that answers your data questions in plain English.
        </p>
      </div>

      <div className="mt-7 flex justify-center border-b border-border">
        <span className="border-b-2 border-auth-accent px-10 pb-2 text-sm font-medium text-foreground">
          Email
        </span>
      </div>

      <form onSubmit={handleSubmit} className="mt-6 space-y-5" noValidate>
        <AuthFormError message={formError ?? hookGlobalError} />

        <div className="space-y-2">
          <Label htmlFor="sign-in-email" className="text-xs font-medium text-foreground">
            Email address
          </Label>
          <Input
            id="sign-in-email"
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            className="h-10 rounded-md"
            aria-invalid={Boolean(emailError)}
            {...form.register('email')}
          />
          <AuthFieldError message={emailError} />
        </div>

        <div className="space-y-2">
          <Label htmlFor="sign-in-password" className="text-xs font-medium text-foreground">
            Password
          </Label>
          <PasswordInput
            id="sign-in-password"
            autoComplete="current-password"
            placeholder="Enter your password"
            className="rounded-md"
            aria-invalid={Boolean(passwordError)}
            {...form.register('password')}
          />
          <AuthFieldError message={passwordError} />
        </div>

        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <input
              id="keep-signed-in"
              type="checkbox"
              checked={remember}
              onChange={(event) => setRemember(event.target.checked)}
              className="h-4 w-4 rounded border-border accent-auth-accent"
            />
            <Label
              htmlFor="keep-signed-in"
              className="text-xs font-normal text-muted-foreground"
            >
              Keep me signed in
            </Label>
          </div>
          <button
            type="button"
            onClick={() => void handleForgotPassword()}
            className="text-xs font-medium text-auth-accent underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-auth-accent"
          >
            Forgot password?
          </button>
        </div>

        <SubmitButton loading={loading} loadingLabel="Signing in...">
          Sign in
        </SubmitButton>
      </form>

      <p className="mt-6 text-center text-xs text-muted-foreground">
        First time here?{' '}
        <Link
          to="/sign-up"
          className="font-medium text-auth-accent underline-offset-4 hover:underline"
        >
          Sign up instead.
        </Link>
      </p>
    </>
  )
}

function ForgotEmailStep({
  initialEmail,
  onSent,
  onBack,
}: {
  initialEmail: string
  onSent: (email: string) => void
  onBack: () => void
}) {
  const { signIn, errors, fetchStatus } = useSignIn()
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const form = useForm<ForgotEmailValues>({
    resolver: zodResolver(forgotEmailSchema),
    defaultValues: { email: initialEmail },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const emailError =
    form.formState.errors.email?.message ?? errors.fields.identifier?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setSubmitting(true)
    try {
      await signIn.reset()
      const { error: createError } = await signIn.create({ identifier: values.email })
      if (createError) {
        setFormError(getClerkErrorMessage(createError))
        return
      }
      const { error: sendError } = await signIn.resetPasswordEmailCode.sendCode()
      if (sendError) {
        setFormError(getClerkErrorMessage(sendError))
        return
      }
      onSent(values.email)
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          Forgot password?
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Enter your email address and we&apos;ll send you a verification code to reset it.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError ?? getClerkGlobalErrorMessage(errors.global)} />

        <div className="space-y-2">
          <Label htmlFor="forgot-email" className="text-xs font-medium text-foreground">
            Email address
          </Label>
          <Input
            id="forgot-email"
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            className="h-10 rounded-md"
            aria-invalid={Boolean(emailError)}
            {...form.register('email')}
          />
          <AuthFieldError message={emailError} />
        </div>

        <SubmitButton loading={loading} loadingLabel="Sending code...">
          Send reset code
        </SubmitButton>
      </form>

      <button
        type="button"
        onClick={onBack}
        className="mt-6 inline-flex items-center gap-1.5 text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to sign in
      </button>
    </>
  )
}

function CodeStep({
  title,
  description,
  submitLabel,
  submittingLabel,
  initialCode = '',
  onSubmitCode,
  onResend,
  resendLabel = 'Resend code',
  footer,
}: {
  title: string
  description: string
  submitLabel: string
  submittingLabel: string
  initialCode?: string
  onSubmitCode: (code: string) => Promise<boolean>
  onResend?: () => Promise<string | null>
  resendLabel?: string
  footer?: ReactNode
}) {
  const [submitting, setSubmitting] = useState(false)
  const [resending, setResending] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const form = useForm<CodeValues>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: initialCode },
  })

  const loading = submitting || form.formState.isSubmitting
  const codeError = form.formState.errors.code?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setNotice(null)
    setSubmitting(true)
    try {
      const ok = await onSubmitCode(values.code)
      if (!ok) {
        setFormError('That verification code could not be accepted. Please try again.')
      }
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  const handleResend = async () => {
    if (!onResend) return
    setFormError(null)
    setNotice(null)
    setResending(true)
    try {
      const error = await onResend()
      if (error) {
        setFormError(error)
      } else {
        setNotice('A new code has been sent.')
      }
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setResending(false)
    }
  }

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          {title}
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">{description}</p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError} />
        {notice && (
          <div
            role="status"
            className="rounded-lg border border-auth-accent/20 bg-auth-accent/5 px-3 py-2 text-sm text-auth-accent"
          >
            {notice}
          </div>
        )}

        <div className="space-y-2">
          <Label htmlFor="verification-code" className="text-xs font-medium text-foreground">
            Verification code
          </Label>
          <Input
            id="verification-code"
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="Enter the 6-digit code"
            className="h-10 rounded-md tracking-[0.18em]"
            aria-invalid={Boolean(codeError)}
            {...form.register('code')}
          />
          <AuthFieldError message={codeError} />
        </div>

        <SubmitButton loading={loading} loadingLabel={submittingLabel}>
          {submitLabel}
        </SubmitButton>

        {onResend && (
          <button
            type="button"
            onClick={() => void handleResend()}
            disabled={resending}
            className="w-full text-center text-xs font-medium text-auth-accent underline-offset-4 hover:underline disabled:opacity-50"
          >
            {resending ? 'Sending...' : resendLabel}
          </button>
        )}
      </form>

      {footer && <div className="mt-6">{footer}</div>}
    </>
  )
}

function ForgotPasswordStep({ onBack }: { onBack: () => void }) {
  const { signIn, errors, fetchStatus } = useSignIn()
  const finalize = useFinalizeSignIn()
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const form = useForm<ForgotPasswordValues>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { password: '', confirmPassword: '' },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const passwordError =
    form.formState.errors.password?.message ?? errors.fields.password?.message
  const confirmError = form.formState.errors.confirmPassword?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setSubmitting(true)
    try {
      const { error } = await signIn.resetPasswordEmailCode.submitPassword({
        password: values.password,
      })
      if (error) {
        setFormError(getClerkErrorMessage(error))
        return
      }
      if (signIn.status === 'complete') {
        await finalize()
        return
      }
      setFormError('Your password was updated, but sign-in could not be completed automatically. Please sign in.')
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          Set a new password
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Choose a strong password with at least 8 characters.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError ?? getClerkGlobalErrorMessage(errors.global)} />

        <div className="space-y-2">
          <Label htmlFor="new-password" className="text-xs font-medium text-foreground">
            New password
          </Label>
          <PasswordInput
            id="new-password"
            autoComplete="new-password"
            placeholder="At least 8 characters"
            className="rounded-md"
            aria-invalid={Boolean(passwordError)}
            {...form.register('password')}
          />
          <AuthFieldError message={passwordError} />
        </div>

        <div className="space-y-2">
          <Label htmlFor="confirm-new-password" className="text-xs font-medium text-foreground">
            Confirm new password
          </Label>
          <PasswordInput
            id="confirm-new-password"
            autoComplete="new-password"
            placeholder="Repeat your new password"
            className="rounded-md"
            aria-invalid={Boolean(confirmError)}
            {...form.register('confirmPassword')}
          />
          <AuthFieldError message={confirmError} />
        </div>

        <SubmitButton loading={loading} loadingLabel="Updating password...">
          Set new password
        </SubmitButton>
      </form>

      <button
        type="button"
        onClick={onBack}
        className="mt-6 inline-flex items-center gap-1.5 text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to sign in
      </button>
    </>
  )
}

function MfaStep({ email, onBack }: { email: string; onBack: () => void }) {
  const { signIn, errors, fetchStatus } = useSignIn()
  const finalize = useFinalizeSignIn()
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [code, setCode] = useState('')

  const form = useForm<CodeValues>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const codeError = form.formState.errors.code?.message ?? errors.fields.code?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setSubmitting(true)
    try {
      const { error } = await signIn.mfa.verifyEmailCode({ code: values.code })
      if (error) {
        setFormError(getClerkErrorMessage(error))
        return
      }
      if (signIn.status === 'complete') {
        await finalize()
        return
      }
      setFormError('Verification could not be completed. Please try again.')
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  const handleResend = async () => {
    setFormError(null)
    const { error } = await signIn.mfa.sendEmailCode()
    if (error) {
      setFormError(getClerkErrorMessage(error))
    }
    return error ? getClerkErrorMessage(error) : null
  }

  const handleBack = async () => {
    await signIn.reset()
    onBack()
  }

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          Verify your identity
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Enter the verification code sent to {email || 'your email address'}.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError ?? getClerkGlobalErrorMessage(errors.global)} />

        <div className="space-y-2">
          <Label htmlFor="mfa-code" className="text-xs font-medium text-foreground">
            Verification code
          </Label>
          <Input
            id="mfa-code"
            type="text"
            inputMode="numeric"
            autoComplete="one-time-code"
            placeholder="Enter the 6-digit code"
            className="h-10 rounded-md tracking-[0.18em]"
            aria-invalid={Boolean(codeError)}
            value={code}
            onChange={(event) => {
              setCode(event.target.value)
              form.setValue('code', event.target.value, { shouldValidate: true })
            }}
          />
          <AuthFieldError message={codeError} />
        </div>

        <SubmitButton loading={loading} loadingLabel="Verifying...">
          Verify and sign in
        </SubmitButton>

        <button
          type="button"
          onClick={() => void handleResend()}
          className="w-full text-center text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
        >
          Resend code
        </button>
      </form>

      <button
        type="button"
        onClick={() => void handleBack()}
        className="mt-6 inline-flex items-center gap-1.5 text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to sign in
      </button>
    </>
  )
}

export default function SignInPage() {
  const [step, setStep] = useState<AuthStep>('sign-in')
  const [email, setEmail] = useState('')

  const handleBackToSignIn = () => {
    setStep('sign-in')
  }

  return (
    <AuthShell>
      {step === 'sign-in' && (
        <SignInStep
          initialEmail={email}
          onEmailChange={setEmail}
          onForgotPassword={(nextEmail) => {
            setEmail(nextEmail)
            setStep('forgot-email')
          }}
          onMfa={(nextEmail) => {
            setEmail(nextEmail)
            setStep('mfa')
          }}
        />
      )}

      {step === 'forgot-email' && (
        <ForgotEmailStep
          initialEmail={email}
          onSent={(nextEmail) => {
            setEmail(nextEmail)
            setStep('forgot-code')
          }}
          onBack={handleBackToSignIn}
        />
      )}

      {step === 'forgot-code' && <ForgotCodeStep email={email} onBack={handleBackToSignIn} />}

      {step === 'forgot-password' && <ForgotPasswordStep onBack={handleBackToSignIn} />}

      {step === 'mfa' && <MfaStep email={email} onBack={handleBackToSignIn} />}
    </AuthShell>
  )
}

function ForgotCodeStep({ email, onBack }: { email: string; onBack: () => void }) {
  const { signIn } = useSignIn()
  const finalize = useFinalizeSignIn()
  const [step, setStep] = useState<'code' | 'password'>('code')

  const verify = useCallback(
    async (code: string) => {
      const { error } = await signIn.resetPasswordEmailCode.verifyCode({ code })
      if (error) throw error
      if (signIn.status === 'needs_new_password') {
        setStep('password')
        return true
      }
      if (signIn.status === 'complete') {
        await finalize()
        return true
      }
      return false
    },
    [finalize, signIn],
  )

  const resend = useCallback(async () => {
    const { error } = await signIn.resetPasswordEmailCode.sendCode()
    return error ? getClerkErrorMessage(error) : null
  }, [signIn])

  if (step === 'password') {
    return <ForgotPasswordStep onBack={onBack} />
  }

  return (
    <CodeStep
      title="Check your email"
      description={`We sent a 6-digit verification code to ${email}. Enter it below to reset your password.`}
      submitLabel="Verify code"
      submittingLabel="Verifying..."
      onSubmitCode={verify}
      onResend={resend}
      footer={
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          Back to sign in
        </button>
      }
    />
  )
}
