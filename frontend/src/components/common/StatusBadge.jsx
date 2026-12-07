const VARIANT_STYLES = {
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  warning: 'bg-amber-50 text-amber-700 border-amber-200',
  error: 'bg-rose-50 text-rose-700 border-rose-200',
  info: 'bg-blue-50 text-blue-700 border-blue-200',
  purple: 'bg-purple-50 text-purple-700 border-purple-200',
  neutral: 'bg-slate-100 text-slate-600 border-slate-200',
}

const DOT_STYLES = {
  success: 'bg-emerald-500',
  warning: 'bg-amber-500',
  error: 'bg-rose-500',
  info: 'bg-blue-500',
  purple: 'bg-purple-500',
  neutral: 'bg-slate-400',
}

export default function StatusBadge({
  label,
  variant = 'neutral',
  showDot = true,
  className = '',
}) {
  const style = VARIANT_STYLES[variant] || VARIANT_STYLES.neutral
  const dot = DOT_STYLES[variant] || DOT_STYLES.neutral

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-medium whitespace-nowrap ${style} ${className}`}
    >
      {showDot && <span className={`h-1.5 w-1.5 rounded-full ${dot}`} />}
      <span>{label}</span>
    </span>
  )
}
