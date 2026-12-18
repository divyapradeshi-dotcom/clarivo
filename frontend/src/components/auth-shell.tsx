import { forwardRef, useState, type ComponentPropsWithoutRef, type ReactNode } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import authIllustration from '../../images/auth1.png'
import { Input } from '@/components/ui/input'
import { cn } from '@/lib/utils'

export function AuthLogo({ className }: { className?: string }) {
  return (
    <div className={cn('flex items-center gap-2.5 text-auth-accent', className)}>
      <svg
        viewBox="0 0 32 32"
        className="h-8 w-8 shrink-0"
        fill="none"
        aria-hidden="true"
      >
        <path
          d="M16 3.5 28.5 27H3.5L16 3.5Z"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinejoin="round"
        />
        <path
          d="M16 11.5 21.5 27H10.5L16 11.5Z"
          stroke="currentColor"
          strokeWidth="1.4"
          strokeLinejoin="round"
        />
      </svg>
      <span className="text-base font-semibold tracking-[0.28em] uppercase">Clarivo</span>
    </div>
  )
}

export default function AuthShell({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen w-full bg-auth-surface lg:grid-cols-2">
      <aside className="relative hidden overflow-hidden bg-auth-panel px-8 py-9 lg:flex lg:flex-col xl:px-12 xl:py-10">
        <div
          className="pointer-events-none absolute -top-24 -left-20 h-72 w-72 rounded-full bg-auth-accent/5 blur-2xl"
          aria-hidden="true"
        />
        <div
          className="pointer-events-none absolute -right-24 bottom-0 h-80 w-80 rounded-full bg-chart-4/5 blur-2xl"
          aria-hidden="true"
        />
        <div className="relative z-10">
          <AuthLogo />
        </div>
        <div className="relative z-10 flex flex-1 items-center justify-center py-8">
          <img
            src={authIllustration}
            alt="Illustration of a team exploring analytics together"
            className="w-full max-w-[500px] select-none object-contain mix-blend-multiply xl:max-w-[560px]"
          />
        </div>
      </aside>

      <main className="flex min-h-screen items-center justify-center bg-auth-surface px-6 py-10 sm:px-10 lg:px-12">
        <div className="w-full max-w-[400px]">
          <AuthLogo className="mb-9 lg:hidden" />
          {children}
        </div>
      </main>
    </div>
  )
}

type PasswordInputProps = Omit<ComponentPropsWithoutRef<'input'>, 'type'> & {
  className?: string
}

export const PasswordInput = forwardRef<HTMLInputElement, PasswordInputProps>(
  ({ className, ...props }, ref) => {
    const [visible, setVisible] = useState(false)

    return (
      <div className="relative">
        <Input
          ref={ref}
          type={visible ? 'text' : 'password'}
          className={cn('h-10 pr-10', className)}
          {...props}
        />
        <button
          type="button"
          onClick={() => setVisible((current) => !current)}
          aria-label={visible ? 'Hide password' : 'Show password'}
          className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-lg text-muted-foreground transition-colors outline-none hover:text-foreground focus-visible:ring-2 focus-visible:ring-auth-accent"
        >
          {visible ? (
            <EyeOff className="h-4 w-4" aria-hidden="true" />
          ) : (
            <Eye className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </div>
    )
  },
)
PasswordInput.displayName = 'PasswordInput'

export function AuthFieldError({ message }: { message?: string }) {
  if (!message) return null
  return (
    <p className="text-xs font-medium text-destructive" role="alert">
      {message}
    </p>
  )
}

export function AuthFormError({ message }: { message?: string | null }) {
  if (!message) return null
  return (
    <div
      role="alert"
      className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
    >
      {message}
    </div>
  )
}
