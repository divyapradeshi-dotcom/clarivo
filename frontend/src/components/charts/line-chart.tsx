import {
  CartesianGrid,
  Line,
  LineChart as RechartsLineChart,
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

export interface LineChartSeries {
  key: string
}

interface LineChartProps<T extends object> {
  data: T[]
  xKey: string
  series: LineChartSeries[]
  config: ChartConfig
  className?: string
  showLegend?: boolean
  showYAxis?: boolean
  xTickFormatter?: (value: string) => string
  yTickFormatter?: (value: number) => string
  tooltipLabelFormatter?: (label: string) => string
  valueFormatters?: Record<string, (value: number) => string>
}

export default function LineChart<T extends object>({
  data,
  xKey,
  series,
  config,
  className,
  showLegend = true,
  showYAxis = true,
  xTickFormatter,
  yTickFormatter,
  tooltipLabelFormatter,
  valueFormatters = {},
}: LineChartProps<T>) {
  return (
    <ChartContainer config={config} className={cn('h-[280px] w-full', className)}>
      <ResponsiveContainer width="100%" height="100%">
        <RechartsLineChart
          data={data as Array<Record<string, unknown>>}
          margin={{ top: 8, right: 8, left: 0, bottom: 0 }}
        >
          <CartesianGrid vertical={false} strokeDasharray="3 3" stroke="var(--border)" />
          <XAxis
            dataKey={xKey}
            tickLine={false}
            axisLine={false}
            tickMargin={8}
            minTickGap={24}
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
          {series.map((item) => (
            <Line
              key={item.key}
              dataKey={item.key}
              name={item.key}
              type="monotone"
              stroke={`var(--color-${item.key})`}
              strokeWidth={2}
              dot={false}
              activeDot={{ r: 4 }}
            />
          ))}
          {showLegend && <ChartLegend content={<ChartLegendContent />} />}
        </RechartsLineChart>
      </ResponsiveContainer>
    </ChartContainer>
  )
}
