import { useUser } from '@clerk/react'
import { Link } from 'react-router-dom'
import { ArrowRight, BellRing, CreditCard, TrendingUp, UserPlus } from 'lucide-react'
import type { LucideIcon } from 'lucide-react'
import AreaChart from '@/components/charts/area-chart'
import ChartSkeleton from '@/components/charts/chart-skeleton'
import KpiCard from '@/components/kpi-card'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '@/components/ui/card'
import { Skeleton } from '@/components/ui/skeleton'
import { useSimulatedLoading } from '@/hooks/useSimulatedLoading'
import { formatCurrency, formatDate } from '@/lib/format'
import { homeRevenueData, kpiMetrics, recentActivity } from '@/lib/mock-data'
import type { ActivityType } from '@/lib/mock-data'
import { cn } from '@/lib/utils'

const homeRevenueConfig = {
  revenue: { label: 'Revenue', color: 'var(--chart-1)' },
}

const activityIcons: Record<ActivityType, LucideIcon> = {
  subscription: TrendingUp,
  payment: CreditCard,
  user: UserPlus,
  alert: BellRing,
}

const activityStyles: Record<ActivityType, string> = {
  subscription: 'bg-chart-1/10 text-chart-1',
  payment: 'bg-chart-2/10 text-chart-2',
  user: 'bg-chart-4/10 text-chart-4',
  alert: 'bg-chart-3/10 text-chart-3',
}

export default function HomePage() {
  const { user } = useUser()
  const isLoading = useSimulatedLoading()
  const firstName = user?.firstName || user?.fullName?.split(' ')[0] || 'there'

  return (
    <div className="space-y-6">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
          Welcome back, {firstName}
        </h1>
        <p className="text-sm text-muted-foreground">
          Here&apos;s a quick overview of your workspace for {formatDate(new Date())}.
        </p>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpiMetrics.map((metric) => (
          <KpiCard key={metric.id} metric={metric} loading={isLoading} />
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader className="flex-row items-start justify-between gap-4">
            <div className="space-y-1">
              <CardTitle>Revenue overview</CardTitle>
              <CardDescription>Revenue performance over the last 6 months</CardDescription>
            </div>
            <Button variant="ghost" size="sm" asChild>
              <Link to="/dashboard">
                View dashboard
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            </Button>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <ChartSkeleton className="h-[220px]" />
            ) : (
              <AreaChart
                data={homeRevenueData}
                xKey="date"
                series={[{ key: 'revenue' }]}
                config={homeRevenueConfig}
                className="h-[220px]"
                showLegend={false}
                xTickFormatter={(value) => formatDate(value, { month: 'short' })}
                yTickFormatter={(value) => formatCurrency(value, { compact: true })}
                tooltipLabelFormatter={(value) =>
                  formatDate(value, { month: 'long', year: 'numeric' })
                }
                valueFormatters={{ revenue: (value) => formatCurrency(value) }}
              />
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent activity</CardTitle>
            <CardDescription>Latest events across your workspace</CardDescription>
          </CardHeader>
          <CardContent>
            {isLoading ? (
              <div className="space-y-4">
                {[0, 1, 2, 3].map((item) => (
                  <div key={item} className="flex items-start gap-3">
                    <Skeleton className="h-8 w-8 rounded-lg" />
                    <div className="flex-1 space-y-2">
                      <Skeleton className="h-4 w-3/4" />
                      <Skeleton className="h-3 w-full" />
                      <Skeleton className="h-3 w-24" />
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <ul className="space-y-4">
                {recentActivity.map((item) => {
                  const Icon = activityIcons[item.type]
                  return (
                    <li key={item.id} className="flex items-start gap-3">
                      <span
                        className={cn(
                          'mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg',
                          activityStyles[item.type],
                        )}
                      >
                        <Icon className="h-4 w-4" aria-hidden="true" />
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-2">
                          <p className="truncate text-sm font-medium text-foreground">
                            {item.title}
                          </p>
                          {item.amount !== undefined && (
                            <span className="shrink-0 text-sm font-medium tabular-nums text-foreground">
                              {formatCurrency(item.amount)}
                            </span>
                          )}
                        </div>
                        <p className="mt-0.5 text-xs text-muted-foreground">{item.description}</p>
                        <p className="mt-1 text-[11px] text-muted-foreground">
                          {formatDate(item.timestamp, {
                            month: 'short',
                            day: 'numeric',
                            hour: 'numeric',
                            minute: '2-digit',
                          })}
                        </p>
                      </div>
                    </li>
                  )
                })}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
