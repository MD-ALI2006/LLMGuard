import { Loader2 } from 'lucide-react'

export default function LoadingState({
  title = 'Loading data...',
  description = 'Fetching latest telemetry and evaluation records.',
  compact = false,
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-2xl border border-slate-200/80 bg-white text-center ${
        compact ? 'p-6' : 'p-10'
      }`}
    >
      <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-purple-50 text-purple-600">
        <Loader2 className="h-5 w-5 animate-spin" />
      </div>
      <h3 className="mt-3 text-sm font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-slate-500">{description}</p>
    </div>
  )
}
