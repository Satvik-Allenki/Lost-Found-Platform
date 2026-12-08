import { useCallback, useEffect, useState } from 'react'
import { CheckCircle2, MapPin, PackageCheck } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'
import { formatDateTime } from '../utils/constants'

export function RecoveryTrackingPage() {
  const [recoveries, setRecoveries] = useState([])
  const [loading, setLoading] = useState(true)
  const [confirmingId, setConfirmingId] = useState('')
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const loadRecoveries = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const { data } = await api.get('/api/recoveries')
      setRecoveries(Array.isArray(data) ? data : [])
    } catch (err) {
      setError(extractApiError(err, 'Unable to load recovery records.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadRecoveries()
  }, [loadRecoveries])

  const handleConfirm = async (matchId) => {
    setConfirmingId(matchId)
    setError('')
    setSuccess('')
    try {
      const { data } = await api.post(`/api/recoveries/${matchId}/confirm`, {})
      setSuccess(
        data.recovery_status === 'recovered'
          ? 'Both parties confirmed! Item is marked as recovered.'
          : 'Your handover confirmation has been recorded. Waiting for the other party.'
      )
      loadRecoveries()
    } catch (err) {
      setError(extractApiError(err, 'Could not confirm handover.'))
    } finally {
      setConfirmingId('')
    }
  }

  return (
    <AppLayout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Recovery Tracking</h1>
        <p className="text-sm text-slate-500 mt-1">
          Coordinate safe campus handover locations and confirm successful item return.
        </p>
      </div>

      <div className="space-y-3 mb-5">
        <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
        <AlertBanner type="success" message={success} onDismiss={() => setSuccess('')} />
      </div>

      {loading ? (
        <LoadingSpinner label="Loading recovery cases..." />
      ) : recoveries.length === 0 ? (
        <EmptyState
          icon={PackageCheck}
          title="No active or past recoveries"
          description="Once ownership verification passes, the Recovery Coordination Agent will schedule a safe campus handover here."
        />
      ) : (
        <div className="space-y-4">
          {recoveries.map((rec) => (
            <article
              key={rec.id}
              className="bg-white border border-slate-200 rounded-2xl p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
            >
              <div className="flex items-start gap-4">
                {rec.image_url ? (
                  <img
                    src={rec.image_url}
                    alt={rec.item_name || 'Recovered item'}
                    className="w-16 h-16 rounded-lg object-cover border border-slate-200 shrink-0"
                  />
                ) : (
                  <div className="w-16 h-16 rounded-lg bg-emerald-50 text-emerald-600 flex items-center justify-center shrink-0">
                    <PackageCheck className="w-6 h-6" />
                  </div>
                )}
                <div>
                  <div className="flex items-center gap-2.5 flex-wrap">
                    <h2 className="font-semibold text-slate-900">
                      {rec.item_name || 'Verified Campus Item'}
                    </h2>
                    <StatusBadge status={rec.recovery_status} />
                  </div>
                  <div className="text-sm text-slate-600 mt-1 flex items-center gap-1.5">
                    <MapPin className="w-4 h-4 text-indigo-600 shrink-0" />
                    <span>{rec.handover_location}</span>
                  </div>
                  <div className="text-xs text-slate-500 mt-2">
                    Owner confirmed: <strong>{rec.owner_confirmation ? 'Yes' : 'Pending'}</strong>{' '}
                    &bull; Finder confirmed:{' '}
                    <strong>{rec.finder_confirmation ? 'Yes' : 'Pending'}</strong>
                    {rec.recovered_at && ` • Recovered ${formatDateTime(rec.recovered_at)}`}
                  </div>
                </div>
              </div>

              {rec.recovery_status !== 'recovered' && (
                <button
                  type="button"
                  disabled={confirmingId === rec.match_id}
                  onClick={() => handleConfirm(rec.match_id)}
                  className="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-lg bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700 disabled:opacity-60 shrink-0"
                >
                  <CheckCircle2 className="w-4 h-4" />
                  {confirmingId === rec.match_id ? 'Confirming...' : 'Confirm Handover'}
                </button>
              )}
            </article>
          ))}
        </div>
      )}
    </AppLayout>
  )
}
