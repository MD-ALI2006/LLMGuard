import { Inbox } from 'lucide-react'
import StatusBadge from './StatusBadge'

export default function EmptyState({
  icon: Icon = Inbox,
  title = 'No records available yet',
  description = 'This view is ready for live backend integration in Phase 2. No simulated or fabricated data is shown.',
  badgeLabel = 'Phase 1 Placeholder',
  action,
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-slate-300 bg-slate-50/70 px-6 py-10 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl border border-slate-200 bg-white text-slate-400 shadow-xs">
        <Icon className="h-6 w-6" />
      </div>
      <div className="mt-3">
        <StatusBadge label={badgeLabel} variant="info" />
      </div>
      <h4 className="mt-3 text-sm font-semibold text-slate-900">{title}</h4>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
