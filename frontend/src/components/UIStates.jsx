import { AlertCircle, CheckCircle2, Inbox, Loader2 } from 'lucide-react'

export function LoadingSpinner({ label = 'Loading...' }) {
  return (
    <div className="flex flex-col items-center justify-center py-12 gap-3 text-slate-500">
      <Loader2 className="w-7 h-7 animate-spin text-indigo-600" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  )
}

export function EmptyState({ icon: Icon = Inbox, title, description, action }) {
  return (
    <div className="bg-white border border-dashed border-slate-300 rounded-xl p-10 text-center flex flex-col items-center">
      <div className="w-12 h-12 rounded-full bg-slate-100 text-slate-500 flex items-center justify-center mb-3">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="text-base font-semibold text-slate-900">{title}</h3>
      {description && <p className="text-sm text-slate-500 mt-1 max-w-md">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

export function AlertBanner({ type = 'error', message, onDismiss }) {
  if (!message) return null
  const isSuccess = type === 'success'
  return (
    <div
      role="alert"
      className={`flex items-start gap-3 rounded-lg border px-4 py-3 text-sm ${
        isSuccess
          ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
          : 'bg-rose-50 border-rose-200 text-rose-800'
      }`}
    >
      {isSuccess ? (
        <CheckCircle2 className="w-5 h-5 shrink-0 mt-0.5 text-emerald-600" />
      ) : (
        <AlertCircle className="w-5 h-5 shrink-0 mt-0.5 text-rose-600" />
      )}
      <div className="flex-1">{message}</div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs font-medium underline opacity-75 hover:opacity-100"
        >
          Dismiss
        </button>
      )}
    </div>
  )
}

