import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ArrowRight, CheckSquare, ShieldAlert } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'

export function OwnershipVerificationPage() {
  const { matchId } = useParams()
  const navigate = useNavigate()
  const [matches, setMatches] = useState([])
  const [verification, setVerification] = useState(null)
  const [answers, setAnswers] = useState({})
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  useEffect(() => {
    let active = true
    async function load() {
      setLoading(true)
      setError('')
      try {
        if (!matchId) {
          const { data } = await api.get('/api/matches')
          if (active) setMatches(Array.isArray(data) ? data : [])
        } else {
          const { data } = await api.get(`/api/verifications/${matchId}`)
          if (active) {
            setVerification(data)
            if (data.submitted_answers) setAnswers(data.submitted_answers)
          }
        }
      } catch (err) {
        if (active) {
          if (err?.response?.status === 404 && matchId) {
            setVerification(null)
          } else {
            setError(extractApiError(err, 'Unable to load verification session.'))
          }
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    load()
    return () => {
      active = false
    }
  }, [matchId])

  const handleStartSession = async () => {
    setError('')
    setSubmitting(true)
    try {
      const { data } = await api.post(`/api/verifications/${matchId}/start`)
      setVerification(data)
    } catch (err) {
      setError(extractApiError(err, 'Could not start verification questions.'))
    } finally {
      setSubmitting(false)
    }
  }

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSuccess('')
    setSubmitting(true)
    try {
      const { data } = await api.post(`/api/verifications/${matchId}/submit`, { answers })
      setVerification(data)
      if (data.verification_status === 'passed') {
        setSuccess('Ownership verified! Redirecting to Recovery Tracking...')
        setTimeout(() => navigate('/recoveries'), 1200)
      } else if (data.verification_status === 'uncertain') {
        setSuccess('Answers submitted. Your claim has been escalated to a Campus Administrator for review.')
      } else {
        setError('Answers did not match the confidential item details.')
      }
    } catch (err) {
      setError(extractApiError(err, 'Could not submit verification answers.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <AppLayout>
      <div className="max-w-2xl mx-auto">
        <div className="mb-6">
          <h1 className="text-2xl font-bold text-slate-900">Ownership Verification</h1>
          <p className="text-sm text-slate-500 mt-1">
            Answer security questions generated from private item features to prove ownership.
          </p>
        </div>

        <div className="space-y-3 mb-5">
          <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
          <AlertBanner type="success" message={success} onDismiss={() => setSuccess('')} />
        </div>

        {loading ? (
          <LoadingSpinner label="Loading verification details..." />
        ) : !matchId ? (
          matches.length === 0 ? (
            <EmptyState
              icon={CheckSquare}
              title="No matches awaiting verification"
              description="Once a high-confidence match is detected, you can start ownership verification from here or Potential Matches."
            />
          ) : (
            <div className="space-y-3">
              {matches.map((m) => (
                <div
                  key={m.id}
                  className="bg-white border border-slate-200 rounded-xl p-5 flex items-center justify-between gap-4"
                >
                  <div>
                    <div className="font-semibold text-slate-900">
                      {m.lost_item?.item_name || 'Matched Item'} ({Math.round(m.overall_score)}% confidence)
                    </div>
                    <div className="mt-1">
                      <StatusBadge status={m.match_status} />
                    </div>
                  </div>
                  <Link
                    to={`/verifications/${m.id}`}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
                  >
                    Open
                    <ArrowRight className="w-4 h-4" />
                  </Link>
                </div>
              ))}
            </div>
          )
        ) : !verification ? (
          <EmptyState
            icon={CheckSquare}
            title="Verification session not started yet"
            description="Generate AI ownership verification questions for this match."
            action={
              <button
                type="button"
                disabled={submitting}
                onClick={handleStartSession}
                className="px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting ? 'Generating Questions...' : 'Generate Verification Questions'}
              </button>
            }
          />
        ) : (
          <form onSubmit={handleSubmit} className="bg-white border border-slate-200 rounded-2xl p-6 space-y-5">
            <div className="flex items-center justify-between">
              <span className="text-sm font-medium text-slate-600">Verification Status</span>
              <StatusBadge status={verification.verification_status} />
            </div>

            {verification.evaluation?.reasoning && (
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-700 flex gap-3">
                <ShieldAlert className="w-5 h-5 text-indigo-600 shrink-0 mt-0.5" />
                <div>
                  <div className="font-semibold text-slate-900">AI Assessment</div>
                  <p className="mt-0.5">{verification.evaluation.reasoning}</p>
                </div>
              </div>
            )}

            {(verification.questions || []).map((q, idx) => {
              const qid = q.id || String(idx)
              const locked = ['passed', 'admin_approved'].includes(verification.verification_status)
              return (
                <div key={qid}>
                  <label className="block text-sm font-medium text-slate-800 mb-1.5">
                    {idx + 1}. {q.prompt}
                  </label>
                  <input
                    type="text"
                    required
                    disabled={locked}
                    value={answers[qid] || ''}
                    onChange={(e) => setAnswers({ ...answers, [qid]: e.target.value })}
                    placeholder="Enter your answer..."
                    className="w-full rounded-lg border border-slate-300 px-3.5 py-2.5 text-sm disabled:bg-slate-100"
                  />
                </div>
              )
            })}

            {!['passed', 'admin_approved'].includes(verification.verification_status) && (
              <button
                type="submit"
                disabled={submitting}
                className="px-5 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700 disabled:opacity-60"
              >
                {submitting ? 'Evaluating Answers...' : 'Submit Answers'}
              </button>
            )}
          </form>
        )}
      </div>
    </AppLayout>
  )
}
