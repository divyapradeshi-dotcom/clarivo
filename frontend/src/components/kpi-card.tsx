import { ArrowDownRight, ArrowUpRight } from 'lucide-react'
import { Badge } from '@/components/ui/badge'
import { Card, CardContent } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { formatCurrency, formatNumber, formatPercent } from '@/lib/format'
import type { KpiMetric } from '@/lib/mock-data'

interface KpiCardProps {
  metric: KpiMetric
  loading?: boolean
}

function formatMetricValue(metric: KpiMetric): string {
  if (metric.format === 'currency') {
    return formatCurrency(metric.value, { compact: true })
  }
  if (metric.format === 'percent') {
    return formatPercent(metric.value, { maximumFractionDigits: 1 })
  }
  return formatNumber(metric.value)
}

function formatMetricExactValue(metric: KpiMetric): string {
  if (metric.format === 'currency') return formatCurrency(metric.value)
  if (metric.format === 'percent') return formatPercent(metric.value, { maximumFractionDigits: 2 })
  return formatNumber(metric.value)
}

export default function KpiCard({ metric, loading = false }: KpiCardProps) {
  if (loading) {
    return (
      <Card>
        <CardContent className="p-5">
          <Skeleton className="h-4 w-24" />
          <div className="mt-3 flex items-end justify-between gap-3">
            <Skeleton className="h-8 w-28" />
            <Skeleton className="h-5 w-16 rounded-full" />
          </div>
          <Skeleton className="mt-3 h-3 w-32" />
        </CardContent>
      </Card>
    )
  }

  const isUp = metric.change >= 0
  const isGood = metric.goodWhen === 'up' ? isUp : !isUp
  const DirectionIcon = isUp ? ArrowUpRight : ArrowDownRight

  return (
    <Card>
      <CardContent className="p-5">
        <p className="text-xs font-medium text-muted-foreground">{metric.label}</p>
        <div className="mt-2 flex items-end justify-between gap-3">
          <p
            className="text-2xl font-semibold tracking-tight tabular-nums text-foreground"
            title={formatMetricExactValue(metric)}
          >
            {formatMetricValue(metric)}
          </p>
          <Badge variant={isGood ? 'success' : 'destructive'} className="shrink-0 tabular-nums">
            <DirectionIcon className="h-3.5 w-3.5" aria-hidden="true" />
            {formatPercent(metric.change, { signed: true, maximumFractionDigits: 1 })}
          </Badge>
        </div>
        <p className="mt-3 text-xs text-muted-foreground">vs previous period</p>
      </CardContent>
    </Card>
  )
}
