import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, useNavigate } from 'react-router-dom'
import { ClerkProvider } from '@clerk/react'
import AppRouter from './router'
import './index.css'

const publishableKey = import.meta.env.VITE_CLERK_PUBLISHABLE_KEY

if (!publishableKey) {
  throw new Error(
    'Missing Clerk publishable key. Add VITE_CLERK_PUBLISHABLE_KEY to frontend/.env.local.',
  )
}

function ClerkWithRouter() {
  const navigate = useNavigate()

  return (
    <ClerkProvider
      publishableKey={publishableKey}
      afterSignOutUrl="/sign-in"
      signInFallbackRedirectUrl="/home"
      signUpFallbackRedirectUrl="/home"
      routerPush={(to) => navigate(to)}
      routerReplace={(to) => navigate(to, { replace: true })}
    >
      <AppRouter />
    </ClerkProvider>
  )
}

const rootEl = document.getElementById('root')
if (rootEl) {
  createRoot(rootEl).render(
    <StrictMode>
      <BrowserRouter>
        <ClerkWithRouter />
      </BrowserRouter>
    </StrictMode>,
  )
}
