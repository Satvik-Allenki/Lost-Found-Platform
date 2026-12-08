import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  CheckSquare,
  FileSearch,
  PackageCheck,
  PlusCircle,
  Search,
  ShieldCheck,
} from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { useAuth } from '../hooks/useAuth'
import { AppLayout } from '../layouts/AppLayout'
import api, { extractApiError } from '../services/api'
import { itemsService } from '../services/itemsService'
import { formatDateTime } from '../utils/constants'

export function UserDashboardPage() {
  const { user } = useAuth()
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [stats, setStats] = useState({
    lostTotal: 0,
    foundTotal: 0,
    matchesTotal: 0,
    pendingVerifications: 0,
    recoveredTotal: 0,
  })
  const [recentLost, setRecentLost] = useState([])
  const [recentFound, setRecentFound] = useState([])

  useEffect(() => {
    let active = true
    async function loadDashboard() {
      setLoading(true)
      setError('')
      try {
        const [lostRes, foundRes] = await Promise.all([
          itemsService.getLostItems({ page: 1, limit: 5, mine_only: true }),
          itemsService.getFoundItems({ page: 1, limit: 5, mine_only: true }),
        ])

        // Optional Phase 5-7 endpoints: gracefully return 0 until implemented
        const [matchesCount, recoveriesCount] = await Promise.all([
          api
            .get('/api/matches')
            .then((r) => (Array.isArray(r.data) ? r.data : r.data?.items || []))
            .catch(() => []),
          api
            .get('/api/recoveries')
            .then((r) => (Array.isArray(r.data) ? r.data : r.data?.items || []))
            .catch(() => []),
        ])

        if (!active) return
        setRecentLost(lostRes.items || [])
        setRecentFound(foundRes.items || [])
        setStats({
          lostTotal: lostRes.total ?? 0,
          foundTotal: foundRes.total ?? 0,
          matchesTotal: matchesCount.length,
          pendingVerifications: matchesCount.filter(
            (m) => m.match_status === 'high_confidence' || m.match_status === 'verifying'
          ).length,
          recoveredTotal: recoveriesCount.filter((r) => r.recovery_status === 'recovered').length,
        })
      } catch (err) {
        if (active) setError(extractApiError(err, 'Failed to load dashboard data.'))
      } finally {
        if (active) setLoading(false)
      }
    }
    loadDashboard()
    return () => {
      active = false
    }
  }, [])

  const cards = [
    { label: 'My Lost Reports', value: stats.lostTotal, icon: Search, color: 'text-blue-600 bg-blue-50' },
    { label: 'My Found Reports', value: stats.foundTotal, icon: PlusCircle, color: 'text-indigo-600 bg-indigo-50' },
    { label: 'Potential Matches', value: stats.matchesTotal, icon: ShieldCheck, color: 'text-violet-600 bg-violet-50' },
    { label: 'Pending Verifications', value: stats.pendingVerifications, icon: CheckSquare, color: 'text-amber-600 bg-amber-50' },
    { label: 'Recovered Items', value: stats.recoveredTotal, icon: PackageCheck, color: 'text-emerald-600 bg-emerald-50' },
  ]

  return (
    <AppLayout>
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-8">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Welcome, {user?.name}</h1>
          <p className="text-sm text-slate-500 mt-1">
            Track your lost &amp; found submissions, AI matches, and recovery status.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link
            to="/report-lost"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
          >
            <Search className="w-4 h-4" />
            Report Lost Item
          </Link>
          <Link
            to="/report-found"
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-white border border-slate-300 text-slate-800 text-sm font-semibold hover:bg-slate-100"
          >
            <PlusCircle className="w-4 h-4" />
            Report Found Item
          </Link>
        </div>
      </div>

      <AlertBanner type="error" message={error} onDismiss={() => setError('')} />

      {loading ? (
        <LoadingSpinner label="Loading your campus dashboard..." />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 mb-8">
            {cards.map(({ label, value, icon: Icon, color }) => (
              <div
                key={label}
                className="bg-white border border-slate-200 rounded-xl p-5 flex items-center gap-4"
              >
                <div className={`w-11 h-11 rounded-lg flex items-center justify-center ${color}`}>
                  <Icon className="w-5 h-5" />
                </div>
                <div>
                  <div className="text-2xl font-bold text-slate-900">{value}</div>
                  <div className="text-xs font-medium text-slate-500">{label}</div>
                </div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <section className="bg-white border border-slate-200 rounded-xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-slate-900">Recent Lost Reports</h2>
                <Link to="/my-reports" className="text-xs font-semibold text-indigo-600 hover:underline">
                  View all
                </Link>
              </div>
              {recentLost.length === 0 ? (
                <EmptyState
                  icon={FileSearch}
                  title="No lost items reported"
                  description="If you misplaced something on campus, submit a lost-item report so our AI agents can search for matches."
                />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {recentLost.map((item) => (
                    <li key={item.id} className="py-3 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="font-medium text-sm text-slate-900 truncate">
                          {item.item_name}
                        </div>
                        <div className="text-xs text-slate-500 truncate">
                          {item.location} &bull; {formatDateTime(item.lost_at)}
                        </div>
                      </div>
                      <StatusBadge status={item.status} />
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="bg-white border border-slate-200 rounded-xl p-6">
              <div className="flex items-center justify-between mb-4">
                <h2 className="font-semibold text-slate-900">Recent Found Reports</h2>
                <Link to="/my-reports" className="text-xs font-semibold text-indigo-600 hover:underline">
                  View all
                </Link>
              </div>
              {recentFound.length === 0 ? (
                <EmptyState
                  icon={PlusCircle}
                  title="No found items reported"
                  description="Found an unattended item on campus? Upload a photo and help reunite it with its owner."
                />
              ) : (
                <ul className="divide-y divide-slate-100">
                  {recentFound.map((item) => (
                    <li key={item.id} className="py-3 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="font-medium text-sm text-slate-900 truncate">
                          {item.item_name}
                        </div>
                        <div className="text-xs text-slate-500 truncate">
                          {item.location} &bull; {formatDateTime(item.found_at)}
                        </div>
                      </div>
                      <StatusBadge status={item.status} />
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </AppLayout>
  )
}

