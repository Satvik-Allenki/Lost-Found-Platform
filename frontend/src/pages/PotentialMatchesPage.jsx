import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowRight, ImageOff, ShieldCheck } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'
import { formatDateTime } from '../utils/constants'

function ItemMiniCard({ label, item }) {
  if (!item) return null
  return (
    <div className="border border-slate-200 rounded-xl p-4 bg-slate-50/60 flex gap-3.5">
      {item.image_url ? (
        <img
          src={item.image_url}
          alt={item.item_name}
          className="w-20 h-20 rounded-lg object-cover border border-slate-200 shrink-0"
        />
      ) : (
        <div className="w-20 h-20 rounded-lg bg-slate-200/70 text-slate-400 flex items-center justify-center shrink-0">
          <ImageOff className="w-5 h-5" />
        </div>
      )}
      <div className="min-w-0 flex-1">
        <div className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600">
          {label}
        </div>
        <div className="font-semibold text-sm text-slate-900 truncate">{item.item_name}</div>
        <div className="text-xs text-slate-500 mt-0.5">
          {item.category} &bull; {item.color}
          {item.brand ? ` • ${item.brand}` : ''}
        </div>
        <p className="text-xs text-slate-600 mt-1.5 line-clamp-2">{item.description}</p>
        <div className="text-[11px] text-slate-500 mt-1.5">
          {item.location} &bull; {formatDateTime(item.event_time)}
        </div>
      </div>
    </div>
  )
}

export function PotentialMatchesPage() {
  const navigate = useNavigate()
  const [matches, setMatches] = useState([])
  const [loading, setLoading] = useState(true)
  const [startingId, setStartingId] = useState('')
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        const { data } = await api.get('/api/matches')
        if (active) setMatches(Array.isArray(data) ? data : [])
      } catch (err) {
        if (active) setError(extractApiError(err, 'Unable to load matches.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [])

  const handleStartVerification = async (matchId) => {
    setStartingId(matchId)
    setError('')
    try {
      await api.post(`/api/verifications/${matchId}/start`)
      navigate(`/verifications/${matchId}`)
    } catch (err) {
      setError(extractApiError(err, 'Could not start verification session.'))
    } finally {
      setStartingId('')
    }
  }

  return (
    <AppLayout>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-slate-900">Potential Matches</h1>
        <p className="text-sm text-slate-500 mt-1">
          AI-scored candidate matches combining image similarity, descriptions, attributes, location, and time.
        </p>
      </div>

      <div className="mb-5">
        <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
      </div>

      {loading ? (
        <LoadingSpinner label="Loading AI-detected matches..." />
      ) : matches.length === 0 ? (
        <EmptyState
          icon={ShieldCheck}
          title="No matches found yet"
          description="When the Matching Agent pairs your report with a compatible submission, it will appear here with confidence explanations."
          action={
            <Link
              to="/my-reports"
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
            >
              View My Reports
            </Link>
          }
        />
      ) : (
        <div className="space-y-6">
          {matches.map((m) => (
            <article key={m.id} className="bg-white border border-slate-200 rounded-2xl p-6 space-y-5">
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-3">
                    <span className="text-lg font-bold text-slate-900">
                      {Math.round(m.overall_score || 0)}% Match Confidence
                    </span>
                    <StatusBadge status={m.match_status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1 flex flex-wrap gap-3">
                    <span>Image: {Math.round(m.image_score || 0)}%</span>
                    <span>Text: {Math.round(m.text_score || 0)}%</span>
                    <span>Attributes: {Math.round(m.attribute_score || 0)}%</span>
                    <span>Location: {Math.round(m.location_score || 0)}%</span>
                    <span>Time: {Math.round(m.time_score || 0)}%</span>
                  </div>
                </div>

                <div>
                  {m.match_status === 'high_confidence' && (
                    <button
                      type="button"
                      disabled={startingId === m.id}
                      onClick={() => handleStartVerification(m.id)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
                    >
                      {startingId === m.id ? 'Starting...' : 'Start Verification'}
                      <ArrowRight className="w-4 h-4" />
                    </button>
                  )}
                  {(m.match_status === 'verifying' || m.match_status === 'admin_review') && (
                    <Link
                      to={`/verifications/${m.id}`}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-amber-600 text-white text-sm font-semibold hover:bg-amber-700"
                    >
                      Open Verification
                      <ArrowRight className="w-4 h-4" />
                    </Link>
                  )}
                  {(m.match_status === 'verified' || m.match_status === 'recovered') && (
                    <Link
                      to="/recoveries"
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 text-white text-sm font-semibold hover:bg-emerald-700"
                    >
                      Track Recovery
                      <ArrowRight className="w-4 h-4" />
                    </Link>
                  )}
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <ItemMiniCard label="Lost Report" item={m.lost_item} />
                <ItemMiniCard label="Found Report" item={m.found_item} />
              </div>

              {Array.isArray(m.match_reasons) && m.match_reasons.length > 0 && (
                <div className="bg-slate-50 rounded-xl p-4">
                  <div className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
                    AI Match Explanation
                  </div>
                  <ul className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-sm text-slate-700 list-disc list-inside">
                    {m.match_reasons.map((reason, idx) => (
                      <li key={idx}>{reason}</li>
                    ))}
                  </ul>
                </div>
              )}
            </article>
          ))}
        </div>
      )}
    </AppLayout>
  )
}
