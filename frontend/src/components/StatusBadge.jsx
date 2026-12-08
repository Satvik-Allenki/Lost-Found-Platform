import { STATUS_STYLES } from '../utils/constants'

export function StatusBadge({ status }) {
  const normalized = String(status || 'active').toLowerCase()
  const classes = STATUS_STYLES[normalized] || 'bg-slate-100 text-slate-700 border-slate-200'
  const label = normalized.replace(/_/g, ' ')

  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border capitalize ${classes}`}
    >
      {label}
    </span>
  )
}

