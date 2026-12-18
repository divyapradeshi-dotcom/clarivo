import { useAuth, useUser } from '@clerk/react'
import { Navigate, Outlet, useLocation } from 'react-router-dom'
import { Loader2 } from 'lucide-react'
import { Skeleton } from '@/components/ui/skeleton'

export interface RedirectLocationState {
  from?: string
}

export function AuthLoadingScreen() {
  return (
    <div
      className="flex min-h-screen w-full items-center justify-center bg-background px-6"
      role="status"
      aria-live="polite"
      aria-label="Loading"
    >
      <div className="w-full max-w-sm space-y-4">
        <div className="flex items-center justify-center gap-2 text-sm font-medium text-muted-foreground">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Loading Clarivo...
        </div>
        <Skeleton className="mx-auto h-8 w-40" />
        <Skeleton className="h-4 w-full" />
        <Skeleton className="mx-auto h-4 w-3/4" />
        <Skeleton className="mx-auto h-10 w-full max-w-xs" />
      </div>
    </div>
  )
}

export default function ProtectedRoute() {
  const { isLoaded, isSignedIn } = useAuth()
  const { isLoaded: userLoaded } = useUser()
  const location = useLocation()

  if (!isLoaded || !userLoaded) {
    return <AuthLoadingScreen />
  }

  if (!isSignedIn) {
    const intendedPath = `${location.pathname}${location.search}${location.hash}`
    return <Navigate to="/sign-in" replace state={{ from: intendedPath } satisfies RedirectLocationState} />
  }

  return <Outlet />
}

export function PublicOnlyRoute() {
  const { isLoaded, isSignedIn } = useAuth()

  if (!isLoaded) {
    return <AuthLoadingScreen />
  }

  if (isSignedIn) {
    return <Navigate to="/home" replace />
  }

  return <Outlet />
}
