import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Bell, Check } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'
import { formatDateTime } from '../utils/constants'

function getActionLink(n) {
  if (!n.reference_id) return null
  if (n.notification_type?.includes('recovery')) return '/recoveries'
  if (n.notification_type?.includes('verification')) return `/verifications/${n.reference_id}`
  return '/matches'
}

export function NotificationsPage() {
  const [items, setItems] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const { data } = await api.get('/api/notifications')
        if (active) setItems(Array.isArray(data) ? data : [])
      } catch (err) {
        if (active) setError(extractApiError(err, 'Unable to load notifications.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [])

  const markRead = async (id) => {
    try {
      await api.patch(`/api/notifications/${id}/read`)
      setItems((prev) => prev.map((n) => (n.id === id ? { ...n, read_status: true } : n)))
    } catch (err) {
      setError(extractApiError(err, 'Failed to mark notification as read.'))
    }
  }

  return (
    <AppLayout>
      <div className="max-w-3xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-slate-900">Notifications</h1>
          <p className="text-sm text-slate-500 mt-1">
            Alerts from the multi-agent system about matches, verification challenges, and handovers.
          </p>
        </div>

        <div className="mb-4">
          <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
        </div>

        {loading ? (
          <LoadingSpinner label="Loading notifications..." />
        ) : items.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="You are all caught up"
            description="Notifications for new matches, verification challenges, and recovery updates will appear here."
          />
        ) : (
          <div className="space-y-3">
            {items.map((n) => {
              const target = getActionLink(n)
              return (
                <div
                  key={n.id}
                  className={`border rounded-xl p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4 ${
                    n.read_status ? 'bg-white border-slate-200' : 'bg-indigo-50/50 border-indigo-200'
                  }`}
                >
                  <div>
                    <div className="flex items-center gap-2 mb-1">
                      <StatusBadge status={n.notification_type} />
                      <span className="text-xs text-slate-500">{formatDateTime(n.created_at)}</span>
                    </div>
                    <div className="text-sm font-medium text-slate-900">{n.message}</div>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    {target && (
                      <Link to={target} className="text-xs font-semibold text-indigo-600 hover:underline">
                        View
                      </Link>
                    )}
                    {!n.read_status && (
                      <button
                        type="button"
                        onClick={() => markRead(n.id)}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-slate-200 bg-white text-xs font-medium text-slate-700 hover:bg-slate-50"
                      >
                        <Check className="w-3.5 h-3.5" />
                        Mark read
                      </button>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
    </AppLayout>
  )
}
