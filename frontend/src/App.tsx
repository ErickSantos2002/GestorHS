import { lazy, Suspense } from 'react'
import { BrowserRouter, Routes, Route, Navigate, Outlet } from 'react-router-dom'
import { AuthProvider } from './auth/AuthContext'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { LoginPage } from './app/pages/LoginPage'
import { AuthCallbackPage } from './app/pages/AuthCallbackPage'
import { Spinner } from './components/ui/Spinner'

const AppRoutes = lazy(() => import('./app/routes'))
const PortalRoutes = lazy(() => import('./portal/routes'))
const ConsultaRoutes = lazy(() => import('./consulta/routes'))

function FullScreenSpinner() {
  return (
    <div className="flex h-screen items-center justify-center bg-background">
      <Spinner className="w-8 h-8" />
    </div>
  )
}

function AppAuthLayout() {
  return (
    <AuthProvider>
      <Outlet />
    </AuthProvider>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<FullScreenSpinner />}>
        <Routes>
          <Route path="/" element={<Navigate to="/app" replace />} />
          <Route element={<AppAuthLayout />}>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/auth/callback" element={<AuthCallbackPage />} />
            <Route path="/app/*" element={<ProtectedRoute><AppRoutes /></ProtectedRoute>} />
          </Route>
          <Route path="/portal/*" element={<PortalRoutes />} />
          <Route path="/consulta/*" element={<ConsultaRoutes />} />
          <Route path="*" element={<Navigate to="/app" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  )
}
