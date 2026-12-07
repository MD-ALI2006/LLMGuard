import StatusBadge from './StatusBadge'

const ACCENT_ICON_BG = {
  purple: 'bg-purple-50 text-purple-600 border-purple-100',
  blue: 'bg-blue-50 text-blue-600 border-blue-100',
  emerald: 'bg-emerald-50 text-emerald-600 border-emerald-100',
  amber: 'bg-amber-50 text-amber-600 border-amber-100',
}

export default function MetricCard({
  title,
  value = '—',
  subtitle,
  icon: Icon,
  accent = 'purple',
  badgeLabel,
  badgeVariant = 'neutral',
}) {
  const iconStyle = ACCENT_ICON_BG[accent] || ACCENT_ICON_BG.purple

  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs transition-shadow hover:shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">
            {title}
          </p>
          <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900">
            {value}
          </p>
        </div>
        {Icon && (
          <div
            className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border ${iconStyle}`}
          >
            <Icon className="h-5 w-5" />
          </div>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3">
        <span className="text-xs text-slate-500">
          {subtitle || 'Awaiting backend metrics'}
        </span>
        {badgeLabel && (
          <StatusBadge label={badgeLabel} variant={badgeVariant} />
        )}
      </div>
    </div>
  )
}
