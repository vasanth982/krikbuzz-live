import { Navigate, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import LoadingSkeleton from './LoadingSkeleton'

export default function ProtectedRoute({ children, requireAdmin = false }) {
  const { isAuthenticated, isAdmin, loading } = useAuth()
  const location = useLocation()

  if (loading) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12">
        <LoadingSkeleton rows={3} />
      </div>
    )
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />
  }

  if (requireAdmin && !isAdmin) {
    return (
      <div className="mx-auto max-w-xl px-4 py-16">
        <div className="broadcast-card p-8 text-center">
          <h2 className="font-display text-2xl font-bold text-red-400">Admin Access Required</h2>
          <p className="mt-2 text-sm text-slate-400">
            This page is restricted to administrators. Your account has the fan role.
          </p>
        </div>
      </div>
    )
  }

  return children
}

