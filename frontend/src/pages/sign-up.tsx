import { useCallback, useState, type ReactNode } from 'react'
import { useSignUp } from '@clerk/react'
import { zodResolver } from '@hookform/resolvers/zod'
import { useForm } from 'react-hook-form'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, Loader2 } from 'lucide-react'
import { z } from 'zod'
import AuthShell, {
  AuthFieldError,
  AuthFormError,
  PasswordInput,
} from '@/components/auth-shell'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { getClerkErrorMessage, getClerkGlobalErrorMessage } from '@/lib/clerk'

type SignUpResource = ReturnType<typeof useSignUp>['signUp']

const signUpSchema = z
  .object({
    firstName: z.string().trim().min(1, 'First name is required.').max(50, 'First name is too long.'),
    lastName: z.string().trim().min(1, 'Last name is required.').max(50, 'Last name is too long.'),
    email: z
      .string()
      .trim()
      .min(1, 'Email address is required.')
      .email('Enter a valid email address.'),
    password: z
      .string()
      .min(8, 'Password must be at least 8 characters.')
      .regex(/[a-z]/, 'Include at least one lowercase letter.')
      .regex(/[A-Z]/, 'Include at least one uppercase letter.')
      .regex(/[0-9]/, 'Include at least one number.'),
    confirmPassword: z.string().min(1, 'Confirm your password.'),
  })
  .refine((values) => values.password === values.confirmPassword, {
    message: 'Passwords do not match.',
    path: ['confirmPassword'],
  })

const codeSchema = z.object({
  code: z
    .string()
    .trim()
    .min(1, 'Enter the verification code.')
    .min(6, 'Enter the 6-digit verification code.'),
})

type SignUpValues = z.infer<typeof signUpSchema>
type CodeValues = z.infer<typeof codeSchema>

async function finalizeSignUpAttempt(
  signUp: SignUpResource,
  navigate: ReturnType<typeof useNavigate>,
  destination: string,
): Promise<void> {
  const { error } = await signUp.finalize({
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

function SignUpFormStep({ onVerify }: { onVerify: (email: string) => void }) {
  const { signUp, errors, fetchStatus } = useSignUp()
  const navigate = useNavigate()
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const form = useForm<SignUpValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: {
      firstName: '',
      lastName: '',
      email: '',
      password: '',
      confirmPassword: '',
    },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const { errors: fieldErrors } = form.formState
  const firstNameError = fieldErrors.firstName?.message ?? errors.fields.firstName?.message
  const lastNameError = fieldErrors.lastName?.message ?? errors.fields.lastName?.message
  const emailError = fieldErrors.email?.message ?? errors.fields.emailAddress?.message
  const passwordError = fieldErrors.password?.message ?? errors.fields.password?.message
  const confirmError = fieldErrors.confirmPassword?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setSubmitting(true)
    try {
      await signUp.reset()
      const { error } = await signUp.password({
        emailAddress: values.email,
        password: values.password,
        firstName: values.firstName,
        lastName: values.lastName,
      })
      if (error) {
        setFormError(getClerkErrorMessage(error))
        return
      }

      if (signUp.status === 'complete') {
        await finalizeSignUpAttempt(signUp, navigate, '/home')
        return
      }

      const { error: sendError } = await signUp.verifications.sendEmailCode()
      if (sendError) {
        setFormError(getClerkErrorMessage(sendError))
        return
      }
      onVerify(values.email)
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
          Create your Clarivo account
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          Start asking questions about your data in plain English.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError ?? getClerkGlobalErrorMessage(errors.global)} />

        <div className="grid gap-4 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="sign-up-first-name" className="text-xs font-medium text-foreground">
              First name
            </Label>
            <Input
              id="sign-up-first-name"
              autoComplete="given-name"
              placeholder="First name"
              className="h-10 rounded-md"
              aria-invalid={Boolean(firstNameError)}
              {...form.register('firstName')}
            />
            <AuthFieldError message={firstNameError} />
          </div>

          <div className="space-y-2">
            <Label htmlFor="sign-up-last-name" className="text-xs font-medium text-foreground">
              Last name
            </Label>
            <Input
              id="sign-up-last-name"
              autoComplete="family-name"
              placeholder="Last name"
              className="h-10 rounded-md"
              aria-invalid={Boolean(lastNameError)}
              {...form.register('lastName')}
            />
            <AuthFieldError message={lastNameError} />
          </div>
        </div>

        <div className="space-y-2">
          <Label htmlFor="sign-up-email" className="text-xs font-medium text-foreground">
            Email address
          </Label>
          <Input
            id="sign-up-email"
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
          <Label htmlFor="sign-up-password" className="text-xs font-medium text-foreground">
            Password
          </Label>
          <PasswordInput
            id="sign-up-password"
            autoComplete="new-password"
            placeholder="At least 8 characters"
            className="rounded-md"
            aria-invalid={Boolean(passwordError)}
            {...form.register('password')}
          />
          <AuthFieldError message={passwordError} />
        </div>

        <div className="space-y-2">
          <Label htmlFor="sign-up-confirm-password" className="text-xs font-medium text-foreground">
            Confirm password
          </Label>
          <PasswordInput
            id="sign-up-confirm-password"
            autoComplete="new-password"
            placeholder="Repeat your password"
            className="rounded-md"
            aria-invalid={Boolean(confirmError)}
            {...form.register('confirmPassword')}
          />
          <AuthFieldError message={confirmError} />
        </div>

        <div id="clerk-captcha" />

        <SubmitButton loading={loading} loadingLabel="Creating account...">
          Create account
        </SubmitButton>
      </form>

      <p className="mt-6 text-center text-xs text-muted-foreground">
        Already have an account?{' '}
        <Link
          to="/sign-in"
          className="font-medium text-auth-accent underline-offset-4 hover:underline"
        >
          Sign in instead.
        </Link>
      </p>
    </>
  )
}

function VerifyEmailStep({ email, onBack }: { email: string; onBack: () => void }) {
  const { signUp, errors, fetchStatus } = useSignUp()
  const navigate = useNavigate()
  const [submitting, setSubmitting] = useState(false)
  const [resending, setResending] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const form = useForm<CodeValues>({
    resolver: zodResolver(codeSchema),
    defaultValues: { code: '' },
  })

  const loading = submitting || fetchStatus === 'fetching' || form.formState.isSubmitting
  const codeError = form.formState.errors.code?.message

  const handleSubmit = form.handleSubmit(async (values) => {
    setFormError(null)
    setNotice(null)
    setSubmitting(true)
    try {
      const { error } = await signUp.verifications.verifyEmailCode({ code: values.code })
      if (error) {
        setFormError(getClerkErrorMessage(error))
        return
      }
      if (signUp.status === 'complete') {
        await finalizeSignUpAttempt(signUp, navigate, '/home')
        return
      }
      if (signUp.status === 'missing_requirements') {
        setFormError('That verification code could not be accepted. Please try again.')
        return
      }
      setFormError('Account creation could not be completed. Please try again.')
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setSubmitting(false)
    }
  })

  const handleResend = async () => {
    setFormError(null)
    setNotice(null)
    setResending(true)
    try {
      const { error } = await signUp.verifications.sendEmailCode()
      if (error) {
        setFormError(getClerkErrorMessage(error))
      } else {
        setNotice('A new code has been sent.')
      }
    } catch (error) {
      setFormError(getClerkErrorMessage(error))
    } finally {
      setResending(false)
    }
  }

  const handleBack = useCallback(async () => {
    await signUp.reset()
    onBack()
  }, [onBack, signUp])

  return (
    <>
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-[26px]">
          Check your email
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          We sent a 6-digit verification code to {email}. Enter it below to finish creating your
          account.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="mt-7 space-y-5" noValidate>
        <AuthFormError message={formError ?? getClerkGlobalErrorMessage(errors.global)} />

        {notice && (
          <div
            role="status"
            className="rounded-lg border border-auth-accent/20 bg-auth-accent/5 px-3 py-2 text-sm text-auth-accent"
          >
            {notice}
          </div>
        )}

        <div className="space-y-2">
          <Label htmlFor="sign-up-code" className="text-xs font-medium text-foreground">
            Verification code
          </Label>
          <Input
            id="sign-up-code"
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

        <SubmitButton loading={loading} loadingLabel="Verifying...">
          Verify and create account
        </SubmitButton>

        <button
          type="button"
          onClick={() => void handleResend()}
          disabled={resending}
          className="w-full text-center text-xs font-medium text-auth-accent underline-offset-4 hover:underline disabled:opacity-50"
        >
          {resending ? 'Sending...' : 'Resend code'}
        </button>
      </form>

      <button
        type="button"
        onClick={() => void handleBack()}
        className="mt-6 inline-flex items-center gap-1.5 text-xs font-medium text-auth-accent underline-offset-4 hover:underline"
      >
        <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
        Back to sign up
      </button>
    </>
  )
}

export default function SignUpPage() {
  const [step, setStep] = useState<'details' | 'verify'>('details')
  const [email, setEmail] = useState('')

  return (
    <AuthShell>
      {step === 'details' && (
        <SignUpFormStep
          onVerify={(nextEmail) => {
            setEmail(nextEmail)
            setStep('verify')
          }}
        />
      )}
      {step === 'verify' && (
        <VerifyEmailStep email={email} onBack={() => setStep('details')} />
      )}
    </AuthShell>
  )
}
