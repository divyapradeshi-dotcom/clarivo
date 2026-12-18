import {
  Bar,
  BarChart as RechartsBarChart,
  CartesianGrid,
  ResponsiveContainer,
  XAxis,
  YAxis,
} from 'recharts'
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from '@/components/ui/chart'
import { cn } from '@/lib/utils'

interface BarChartProps<T extends object> {
  data: T[]
  xKey: string
  dataKey: string
  config: ChartConfig
  className?: string
  showLegend?: boolean
  showYAxis?: boolean
  xTickFormatter?: (value: string) => string
  yTickFormatter?: (value: number) => string
  tooltipLabelFormatter?: (label: string) => string
  valueFormatters?: Record<string, (value: number) => string>
}

export default function BarChart<T extends object>({
  data,
  xKey,
  dataKey,
  config,
  className,
  showLegend = true,
  showYAxis = true,
  xTickFormatter,
  yTickFormatter,
  tooltipLabelFormatter,
  valueFormatters = {},
}: BarChartProps<T>) {
  return (
    <ChartContainer config={config} className={cn('h-[280px] w-full', className)}>
      <ResponsiveContainer width="100%" height="100%">
        <RechartsBarChart
          data={data as Array<Record<string, unknown>>}
          margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
        >
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="var(--border)" />
          <XAxis
            dataKey={xKey}
            tickLine={false}
            axisLine={false}
            tickMargin={8}
            tickFormatter={xTickFormatter}
          />
          {showYAxis && (
            <YAxis
              tickLine={false}
              axisLine={false}
              width={48}
              tickMargin={4}
              tickFormatter={yTickFormatter}
            />
          )}
          <ChartTooltip
            cursor={false}
            content={
              <ChartTooltipContent
                labelFormatter={
                  tooltipLabelFormatter
                    ? (label) => tooltipLabelFormatter(String(label))
                    : undefined
                }
                formatter={(value, name) => {
                  const format = valueFormatters[name]
                  return format ? format(Number(value)) : String(value ?? '')
                }}
              />
            }
          />
          <Bar
            dataKey={dataKey}
            name={dataKey}
            fill={`var(--color-${dataKey})`}
            radius={[6, 6, 0, 0]}
            maxBarSize={64}
          />
          {showLegend && <ChartLegend content={<ChartLegendContent />} />}
        </RechartsBarChart>
      </ResponsiveContainer>
    </ChartContainer>
  )
}
