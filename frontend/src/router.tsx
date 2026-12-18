import { useEffect } from 'react'
import { useAuth, useClerk } from '@clerk/react'
import { Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import Layout from '@/components/layout'
import ProtectedRoute, { PublicOnlyRoute } from '@/components/protected-route'
import { configureApiAuth } from '@/lib/api-auth'
import AskPage from '@/pages/ask'
import DashboardPage from '@/pages/dashboard'
import HistoryPage from '@/pages/history'
import HomePage from '@/pages/home'
import NotFoundPage from '@/pages/not-found'
import ProfilePage from '@/pages/profile'
import SavedQueriesPage from '@/pages/saved-queries'
import SignInPage from '@/pages/sign-in'
import SignUpPage from '@/pages/sign-up'

function ApiAuthBridge() {
  const { getToken } = useAuth()
  const { signOut } = useClerk()
  const navigate = useNavigate()

  useEffect(() => {
    configureApiAuth({
      getToken: () => getToken(),
      onUnauthorized: async () => {
        await signOut()
        navigate('/sign-in', { replace: true })
      },
    })
    return () => {
      configureApiAuth({ getToken: null, onUnauthorized: null })
    }
  }, [getToken, navigate, signOut])

  return null
}

export default function AppRouter() {
  return (
    <>
      <ApiAuthBridge />
      <Routes>
        <Route element={<PublicOnlyRoute />}>
          <Route path="/sign-in/*" element={<SignInPage />} />
          <Route path="/sign-up/*" element={<SignUpPage />} />
        </Route>

        <Route path="/" element={<Layout />}>
          <Route path="ask" element={<AskPage />} />
          <Route path="history" element={<HistoryPage />} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="dashboard" element={<DashboardPage />} />
          <Route path="saved-queries" element={<SavedQueriesPage />} />
        </Route>

        <Route element={<ProtectedRoute />}>
          <Route path="/" element={<Layout />}>
            <Route index element={<Navigate to="/home" replace />} />
            <Route path="home" element={<HomePage />} />
            <Route path="history" element={<HistoryPage />} />
            <Route path="dashboard" element={<DashboardPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="ask" element={<AskPage />} />
            <Route path="saved-queries" element={<SavedQueriesPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Route>
      </Routes>
    </>
  )
}
