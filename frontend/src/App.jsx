import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { ProtectedRoute } from './components/ProtectedRoute'
import { AuthProvider } from './context/AuthContext'
import { AdminDashboardPage } from './pages/AdminDashboardPage'
import { LandingPage } from './pages/LandingPage'
import { LoginPage } from './pages/LoginPage'
import { MyReportsPage } from './pages/MyReportsPage'
import { NotificationsPage } from './pages/NotificationsPage'
import { OwnershipVerificationPage } from './pages/OwnershipVerificationPage'
import { PotentialMatchesPage } from './pages/PotentialMatchesPage'
import { RecoveryTrackingPage } from './pages/RecoveryTrackingPage'
import { RegisterPage } from './pages/RegisterPage'
import { ReportFoundPage } from './pages/ReportFoundPage'
import { ReportLostPage } from './pages/ReportLostPage'
import { UserDashboardPage } from './pages/UserDashboardPage'

export default function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<LandingPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />

          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <UserDashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/report-lost"
            element={
              <ProtectedRoute>
                <ReportLostPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/report-found"
            element={
              <ProtectedRoute>
                <ReportFoundPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/my-reports"
            element={
              <ProtectedRoute>
                <MyReportsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/matches"
            element={
              <ProtectedRoute>
                <PotentialMatchesPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/verifications"
            element={
              <ProtectedRoute>
                <OwnershipVerificationPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/verifications/:matchId"
            element={
              <ProtectedRoute>
                <OwnershipVerificationPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/notifications"
            element={
              <ProtectedRoute>
                <NotificationsPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/recoveries"
            element={
              <ProtectedRoute>
                <RecoveryTrackingPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute requireAdmin>
                <AdminDashboardPage />
              </ProtectedRoute>
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    </AuthProvider>
  )
}

