import { AlertTriangle, RefreshCw } from 'lucide-react'

export default function ErrorState({
  title = 'Unable to load data',
  message = 'The backend service is not connected yet. Connect FastAPI in Phase 2 to enable live data.',
  onRetry,
  retryLabel = 'Try Again',
}) {
  return (
    <div className="rounded-2xl border border-rose-200 bg-rose-50/60 p-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-rose-100 text-rose-600">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-rose-900">{title}</h3>
            <p className="mt-1 text-xs text-rose-700">{message}</p>
          </div>
        </div>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl border border-rose-300 bg-white px-3.5 py-2 text-xs font-semibold text-rose-700 transition hover:bg-rose-50 cursor-pointer"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            {retryLabel}
          </button>
        )}
      </div>
    </div>
  )
}
