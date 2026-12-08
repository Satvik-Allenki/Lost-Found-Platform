import { useCallback, useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileSearch, ImageOff, Trash2 } from 'lucide-react'
import { StatusBadge } from '../components/StatusBadge'
import { AlertBanner, EmptyState, LoadingSpinner } from '../components/UIStates'
import { AppLayout } from '../layouts/AppLayout'
import { extractApiError } from '../services/api'
import { itemsService } from '../services/itemsService'
import { formatDateTime, ITEM_CATEGORIES } from '../utils/constants'

export function MyReportsPage() {
  const [activeTab, setActiveTab] = useState('lost')
  const [category, setCategory] = useState('')
  const [page, setPage] = useState(1)
  const [data, setData] = useState({ items: [], total: 0, page: 1, pages: 1 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const loadReports = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const params = { page, limit: 8, mine_only: true }
      if (category) params.category = category
      const res =
        activeTab === 'lost'
          ? await itemsService.getLostItems(params)
          : await itemsService.getFoundItems(params)
      setData(res)
    } catch (err) {
      setError(extractApiError(err, 'Failed to fetch reports.'))
    } finally {
      setLoading(false)
    }
  }, [activeTab, category, page])

  useEffect(() => {
    loadReports()
  }, [loadReports])

  const handleDelete = async (id) => {
    setError('')
    setNotice('')
    try {
      if (activeTab === 'lost') {
        await itemsService.deleteLostItem(id)
      } else {
        await itemsService.deleteFoundItem(id)
      }
      setNotice('Report deleted.')
      loadReports()
    } catch (err) {
      setError(extractApiError(err, 'Could not delete report.'))
    }
  }

  return (
    <AppLayout>
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">My Reports</h1>
          <p className="text-sm text-slate-500 mt-1">
            View and manage all lost and found submissions you created.
          </p>
        </div>

        <div className="flex items-center gap-3">
          <select
            value={category}
            onChange={(e) => {
              setCategory(e.target.value)
              setPage(1)
            }}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            aria-label="Filter by category"
          >
            <option value="">All Categories</option>
            {ITEM_CATEGORIES.map((cat) => (
              <option key={cat} value={cat}>
                {cat}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="flex gap-2 border-b border-slate-200 mb-6">
        {['lost', 'found'].map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => {
              setActiveTab(tab)
              setPage(1)
            }}
            className={`px-4 py-2.5 text-sm font-semibold border-b-2 transition-colors capitalize ${
              activeTab === tab
                ? 'border-indigo-600 text-indigo-600'
                : 'border-transparent text-slate-500 hover:text-slate-800'
            }`}
          >
            {tab} Items
          </button>
        ))}
      </div>

      <div className="space-y-3 mb-5">
        <AlertBanner type="error" message={error} onDismiss={() => setError('')} />
        <AlertBanner type="success" message={notice} onDismiss={() => setNotice('')} />
      </div>

      {loading ? (
        <LoadingSpinner label="Loading your reports..." />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={FileSearch}
          title={`No ${activeTab} reports yet`}
          description={`Submit a ${activeTab} item report to start automated AI matching.`}
          action={
            <Link
              to={activeTab === 'lost' ? '/report-lost' : '/report-found'}
              className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold hover:bg-indigo-700"
            >
              Report {activeTab === 'lost' ? 'Lost' : 'Found'} Item
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {data.items.map((item) => (
              <article
                key={item.id}
                className="bg-white border border-slate-200 rounded-xl p-5 flex gap-4"
              >
                {item.image_url ? (
                  <img
                    src={item.image_url}
                    alt={item.item_name}
                    className="w-24 h-24 rounded-lg object-cover border border-slate-200 shrink-0"
                  />
                ) : (
                  <div className="w-24 h-24 rounded-lg bg-slate-100 text-slate-400 flex items-center justify-center shrink-0">
                    <ImageOff className="w-6 h-6" />
                  </div>
                )}

                <div className="flex-1 min-w-0">
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="font-semibold text-slate-900 truncate">{item.item_name}</h2>
                    <StatusBadge status={item.status} />
                  </div>
                  <div className="text-xs text-slate-500 mt-1">
                    {item.category} &bull; {item.color}
                    {item.brand ? ` • ${item.brand}` : ''}
                  </div>
                  <p className="text-sm text-slate-600 mt-2 line-clamp-2">{item.description}</p>
                  <div className="mt-3 flex items-center justify-between text-xs text-slate-500">
                    <span>
                      {item.location} &bull; {formatDateTime(item.lost_at || item.found_at)}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleDelete(item.id)}
                      className="inline-flex items-center gap-1 text-rose-600 hover:underline font-medium"
                    >
                      <Trash2 className="w-3.5 h-3.5" />
                      Delete
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>

          {data.pages > 1 && (
            <div className="mt-6 flex items-center justify-center gap-3">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-sm disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-sm text-slate-600">
                Page {data.page} of {data.pages}
              </span>
              <button
                type="button"
                disabled={page >= data.pages}
                onClick={() => setPage((p) => p + 1)}
                className="px-3 py-1.5 rounded-lg border border-slate-300 text-sm disabled:opacity-50"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}
    </AppLayout>
  )
}

