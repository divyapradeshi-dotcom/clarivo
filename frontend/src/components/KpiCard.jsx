import { formatKpiValue } from '../utils/format'

export default function KpiCard({ label, value, unit }) {
  const { display, exact, unitLabel } = formatKpiValue(value, unit)

  return (
    <div className="rounded-xl border border-slate-200 bg-gradient-to-br from-white to-slate-50 px-4 py-4 shadow-sm sm:px-5">
      <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
      <p
        className="mt-1.5 break-words text-3xl font-semibold tracking-tight text-slate-900 tabular-nums sm:text-4xl"
        title={exact || undefined}
      >
        {display}
      </p>
      {unitLabel && (
        <p className="mt-1 text-xs font-medium uppercase tracking-wide text-slate-400">
          {unitLabel}
        </p>
      )}
    </div>
  )
}
