import { useCallback, useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, ShieldAlert, XCircle } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'
import { formatDateTime } from '../utils/constants'

export function AdminDashboardPage() {
  const [tab, setTab] = useState('verifications')
  const [summary, setSummary] = useState(null)
  const [verifications, setVerifications] = useState([])
  const [matches, setMatches] = useState([])
  const [reportsData, setReportsData] = useState({ lost_items: [], found_items: [], workflow_failures: [] })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadAll = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [dashRes, verRes, matchRes, repRes] = await Promise.all([
        api.get('/api/admin/dashboard'),
        api.get('/api/admin/verifications'),
        api.get('/api/admin/matches'),
        api.get('/api/admin/reports'),
      ])
      setSummary(dashRes.data)
      setVerifications(verRes.data || [])
      setMatches(matchRes.data || [])
      setReportsData(repRes.data || { lost_items: [], found_items: [], workflow_failures: [] })
    } catch (err) {
      setError(extractApiError(err, 'Failed to load administrator data.'))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadAll()
  }, [loadAll])

  const handleReview = async (verificationId, decision) => {
    setError('')
    setNotice('')
    try {
      await api.post(`/api/admin/verifications/${verificationId}/review`, {
        decision,
        notes: `Reviewed by admin (${decision})`,
      })
      setNotice(`Verification ${decision === 'approve' ? 'approved and recovery initiated' : 'rejected'}.`)
      loadAll()
    } catch (err) {
      setError(extractApiError(err, 'Failed to submit admin review.'))
    }
  }

  return (
    <AppLayout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Administrator Console</h1>
        <p className="text-sm text-slate-500 mt-1">
          Monitor campus reports, AI match confidence, uncertain ownership claims, and agent workflow health.
        </p>
      </div>

      <div className="space-y-3 mb-5">
        <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
        <AlertBanner type="success" message={notice} onDismiss={() => setNotice('')} />
      </div>

      {loading ? (
        <LoadingSpinner label="Loading admin console..." />
      ) : (
        <>
          {summary && (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 mb-8">
              {Object.entries(summary).map(([key, val]) => (
                <div key={key} className="bg-white border border-slate-200 rounded-xl p-5">
                  <div className="text-2xl font-bold text-slate-900">{String(val)}</div>
                  <div className="text-xs font-medium text-slate-500 capitalize mt-1">
                    {key.replace(/_/g, ' ')}
                  </div>
                </div>
              ))}
            </div>
          )}

          <div className="flex flex-wrap gap-2 border-b border-slate-200 mb-6">
            {[
              { id: 'verifications', label: `Verifications (${verifications.length})` },
              { id: 'matches', label: `Matches (${matches.length})` },
              { id: 'reports', label: `Reports (${reportsData.lost_items.length + reportsData.found_items.length})` },
              { id: 'failures', label: `Workflow Failures (${reportsData.workflow_failures.length})` },
            ].map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={`px-4 py-2.5 text-sm font-semibold border-b-2 transition-colors ${
                  tab === t.id
                    ? 'border-indigo-600 text-indigo-600'
                    : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {tab === 'verifications' && (
            <div className="space-y-4">
              {verifications.length === 0 ? (
                <EmptyState icon={ShieldAlert} title="No verification records yet" />
              ) : (
                verifications.map((v) => (
                  <div key={v.id} className="bg-white border border-slate-200 rounded-xl p-5 space-y-3">
                    <div className="flex items-center justify-between gap-3 flex-wrap">
                      <div className="font-semibold text-slate-900">
                        {v.item_name || 'Matched Item'} &bull; Match {v.match_id}
                      </div>
                      <StatusBadge status={v.verification_status} />
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs bg-slate-50 rounded-lg p-3">
                      <div>
                        <span className="font-semibold text-slate-700">Found Private Features:</span>{' '}
                        {v.found_private_features || '—'}
                      </div>
                      <div>
                        <span className="font-semibold text-slate-700">Lost Private Features:</span>{' '}
                        {v.lost_private_features || '—'}
                      </div>
                    </div>
                    {v.submitted_answers && (
                      <div className="text-xs text-slate-700">
                        <strong>Submitted Answers:</strong> {JSON.stringify(v.submitted_answers)}
                      </div>
                    )}
                    {v.evaluation?.reasoning && (
                      <div className="text-xs text-slate-600">
                        <strong>AI Reasoning:</strong> {v.evaluation.reasoning}
                      </div>
                    )}
                    {['uncertain', 'failed', 'pending'].includes(v.verification_status) && (
                      <div className="flex gap-3 pt-1">
                        <button
                          type="button"
                          onClick={() => handleReview(v.id, 'approve')}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-emerald-600 text-white text-xs font-semibold hover:bg-emerald-700"
                        >
                          <CheckCircle2 className="w-4 h-4" />
                          Approve Ownership
                        </button>
                        <button
                          type="button"
                          onClick={() => handleReview(v.id, 'reject')}
                          className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-rose-600 text-white text-xs font-semibold hover:bg-rose-700"
                        >
                          <XCircle className="w-4 h-4" />
                          Reject Claim
                        </button>
                      </div>
                    )}
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'matches' && (
            <div className="space-y-3">
              {matches.length === 0 ? (
                <EmptyState icon={ShieldAlert} title="No matches recorded yet" />
              ) : (
                matches.map((m) => (
                  <div key={m.id} className="bg-white border border-slate-200 rounded-xl p-4 flex items-center justify-between">
                    <div>
                      <div className="font-semibold text-sm text-slate-900">
                        {m.lost_item?.item_name || 'Lost'} &harr; {m.found_item?.item_name || 'Found'}
                      </div>
                      <div className="text-xs text-slate-500">
                        Score: {Math.round(m.overall_score)}% &bull; {formatDateTime(m.created_at)}
                      </div>
                    </div>
                    <StatusBadge status={m.match_status} />
                  </div>
                ))
              )}
            </div>
          )}

          {tab === 'reports' && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <div className="bg-white border border-slate-200 rounded-xl p-5">
                <h2 className="font-semibold text-slate-900 mb-3">Lost Reports</h2>
                <ul className="divide-y divide-slate-100 text-sm">
                  {reportsData.lost_items.map((item) => (
                    <li key={item.id} className="py-2.5 flex items-center justify-between">
                      <span>{item.item_name} ({item.location})</span>
                      <StatusBadge status={item.status} />
                    </li>
                  ))}
                </ul>
              </div>
              <div className="bg-white border border-slate-200 rounded-xl p-5">
                <h2 className="font-semibold text-slate-900 mb-3">Found Reports</h2>
                <ul className="divide-y divide-slate-100 text-sm">
                  {reportsData.found_items.map((item) => (
                    <li key={item.id} className="py-2.5 flex items-center justify-between">
                      <span>{item.item_name} ({item.location})</span>
                      <StatusBadge status={item.status} />
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {tab === 'failures' && (
            <div className="space-y-3">
              {reportsData.workflow_failures.length === 0 ? (
                <EmptyState icon={AlertTriangle} title="No agent workflow failures logged" />
              ) : (
                reportsData.workflow_failures.map((log) => (
                  <div key={log.id} className="bg-white border border-rose-200 rounded-xl p-4">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-sm text-rose-800">
                        Stage: {log.stage} ({log.report_type})
                      </span>
                      <StatusBadge status={log.status} />
                    </div>
                    <p className="text-xs text-slate-600 mt-1">{log.error_message}</p>
                    <div className="text-[11px] text-slate-400 mt-1">{formatDateTime(log.created_at)}</div>
                  </div>
                ))
              )}
            </div>
          )}
        </>
      )}
    </AppLayout>
  )
}
