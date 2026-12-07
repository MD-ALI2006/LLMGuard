import { Menu, RefreshCw, ExternalLink, FileCode2 } from 'lucide-react'
import StatusBadge from '../common/StatusBadge'
import { SWAGGER_DOCS_URL } from '../../config/navigation'

function getBackendBadge(backendHealth) {
  if (!backendHealth || backendHealth.status === 'checking') {
    return { label: 'Backend: Checking...', variant: 'info' }
  }
  if (backendHealth.status === 'connected') {
    return { label: 'Backend: Connected', variant: 'success' }
  }
  if (backendHealth.status === 'degraded') {
    return { label: 'Backend: Degraded', variant: 'warning' }
  }
  return { label: 'Backend: Disconnected', variant: 'error' }
}

export default function Navbar({
  title,
  description,
  onMenuOpen,
  onRefresh,
  isRefreshing = false,
  lastRefreshed,
  backendHealth,
}) {
  const badge = getBackendBadge(backendHealth)

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur-sm">
      <div className="flex flex-col gap-3 px-4 py-3.5 sm:px-6 lg:flex-row lg:items-center lg:justify-between lg:px-8">
        <div className="flex items-start gap-3">
          <button
            type="button"
            onClick={onMenuOpen}
            className="mt-0.5 inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-slate-200 bg-white text-slate-600 hover:bg-slate-50 lg:hidden cursor-pointer"
            aria-label="Open navigation"
          >
            <Menu className="h-5 w-5" />
          </button>

          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-lg font-bold tracking-tight text-slate-900 sm:text-xl">
                {title}
              </h1>
              {lastRefreshed && (
                <span className="hidden text-[11px] text-slate-400 sm:inline">
                  Updated {lastRefreshed}
                </span>
              )}
            </div>
            <p className="mt-0.5 text-xs text-slate-500 sm:text-sm">
              {description}
            </p>
          </div>
        </div>

        {/* Right controls: Backend indicator, Refresh, Swagger Docs */}
        <div className="flex flex-wrap items-center gap-2.5">
          <StatusBadge
            label={badge.label}
            variant={badge.variant}
            className="py-1.5"
          />

          <button
            type="button"
            onClick={onRefresh}
            disabled={isRefreshing}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 shadow-2xs transition hover:bg-slate-50 disabled:opacity-60 cursor-pointer"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-slate-500 ${
                isRefreshing ? 'animate-spin text-purple-600' : ''
              }`}
            />
            <span>{isRefreshing ? 'Refreshing...' : 'Refresh'}</span>
          </button>

          <a
            href={SWAGGER_DOCS_URL}
            target="_blank"
            rel="noreferrer"
            title="Open FastAPI Swagger Documentation"
            className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-3 py-2 text-xs font-semibold text-blue-700 transition hover:bg-blue-100"
          >
            <FileCode2 className="h-3.5 w-3.5" />
            <span>Swagger Docs</span>
            <ExternalLink className="h-3 w-3 opacity-75" />
          </a>
        </div>
      </div>
    </header>
  )
}
