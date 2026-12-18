import { Card, CardContent } from '@/components/ui/card'
import { formatKpiValue } from '@/utils/format'

interface KpiCardProps {
  label: string
  value: number | string | null | undefined
  unit?: string | null
}

export default function KpiCard({ label, value, unit }: KpiCardProps) {
  const { display, exact, unitLabel } = formatKpiValue(value, unit)
  const isNegative = typeof value === 'number' && value < 0

  return (
    <Card className="bg-white">
      <CardContent className="px-4 py-4 sm:px-5">
        <p className="text-xs font-medium text-muted-foreground">{label}</p>
        <p
          className={`mt-1.5 break-words text-3xl font-semibold tracking-tight tabular-nums sm:text-4xl ${
            isNegative ? 'text-destructive' : 'text-foreground'
          }`}
          title={exact || undefined}
        >
          {display}
        </p>
        {unitLabel && (
          <p className="mt-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
            {unitLabel}
          </p>
        )}
      </CardContent>
    </Card>
  )
}
