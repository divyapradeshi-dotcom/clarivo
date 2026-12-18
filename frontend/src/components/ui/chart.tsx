import * as React from 'react'
import * as RechartsPrimitive from 'recharts'
import { cn } from '@/lib/utils'

export type ChartConfig = Record<
  string,
  {
    label?: React.ReactNode
    color?: string
  }
>

const ChartContext = React.createContext<{ config: ChartConfig } | null>(null)

function useChart() {
  const ctx = React.useContext(ChartContext)
  return ctx ?? { config: {} }
}

export interface ChartContainerProps extends React.HTMLAttributes<HTMLDivElement> {
  config: ChartConfig
  children: React.ReactElement
}

const ChartContainer = React.forwardRef<HTMLDivElement, ChartContainerProps>(
  ({ id, className, children, config, ...props }, ref) => {
    const uniqueId = React.useId()
    const chartId = `chart-${id || uniqueId.replace(/:/g, '')}`

    const cssVars = React.useMemo(() => {
      const vars: Record<string, string> = {}
      for (const [key, item] of Object.entries(config)) {
        if (item?.color) {
          vars[`--color-${key}`] = item.color
        }
      }
      return vars
    }, [config])

    return (
      <ChartContext.Provider value={{ config }}>
        <div
          data-chart={chartId}
          ref={ref}
          style={cssVars as React.CSSProperties}
          className={cn('w-full text-xs', className)}
          {...props}
        >
          {children}
        </div>
      </ChartContext.Provider>
    )
  },
)
ChartContainer.displayName = 'ChartContainer'

const ChartTooltip = RechartsPrimitive.Tooltip

interface TooltipPayloadItem {
  name?: string
  dataKey?: string | number
  value?: unknown
  color?: string
  payload?: Record<string, unknown>
}

interface ChartTooltipContentProps {
  active?: boolean
  payload?: TooltipPayloadItem[]
  label?: string | number
  className?: string
  hideLabel?: boolean
  formatter?: (value: unknown, name: string) => [React.ReactNode, React.ReactNode] | React.ReactNode
  labelFormatter?: (label: string | number) => React.ReactNode
}

function ChartTooltipContent({
  active,
  payload,
  label,
  className,
  hideLabel = false,
  formatter,
  labelFormatter,
}: ChartTooltipContentProps) {
  const { config } = useChart()

  if (!active || !payload || payload.length === 0) {
    return null
  }

  const formattedLabel = labelFormatter && label !== undefined ? labelFormatter(label) : label

  return (
    <div
      className={cn(
        'min-w-[140px] rounded-lg border border-border bg-popover px-3 py-2 text-xs text-popover-foreground shadow-md',
        className,
      )}
    >
      {!hideLabel && formattedLabel !== undefined && formattedLabel !== '' && (
        <div className="mb-1.5 font-medium text-foreground">{formattedLabel}</div>
      )}
      <div className="grid gap-1">
        {payload.map((item, idx) => {
          const key = String(item.dataKey || item.name || idx)
          const cfg = config[key]
          const displayName = cfg?.label ?? item.name ?? key
          let renderedValue: React.ReactNode = String(item.value ?? '')
          let renderedName: React.ReactNode = displayName

          if (formatter) {
            const res = formatter(item.value, String(item.name ?? key))
            if (Array.isArray(res)) {
              renderedValue = res[0]
              renderedName = res[1]
            } else {
              renderedValue = res
            }
          }

          return (
            <div key={key} className="flex items-center justify-between gap-4">
              <div className="flex items-center gap-1.5 text-muted-foreground">
                <span
                  className="h-2 w-2 shrink-0 rounded-[2px]"
                  style={{ backgroundColor: item.color || cfg?.color || 'var(--chart-1)' }}
                />
                <span>{renderedName}</span>
              </div>
              <span className="font-mono font-medium tabular-nums text-foreground">
                {renderedValue}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

const ChartLegend = RechartsPrimitive.Legend

function ChartLegendContent({
  payload,
  className,
}: {
  payload?: Array<{ value?: string; dataKey?: string; color?: string }>
  className?: string
}) {
  const { config } = useChart()
  if (!payload?.length) return null

  return (
    <div className={cn('flex flex-wrap items-center justify-center gap-4 pt-3 text-xs', className)}>
      {payload.map((item, index) => {
        const key = String(item.dataKey || item.value || index)
        const cfg = config[key]
        return (
          <div key={key} className="flex items-center gap-1.5 text-muted-foreground">
            <span
              className="h-2 w-2 shrink-0 rounded-[2px]"
              style={{ backgroundColor: item.color || cfg?.color || 'var(--chart-1)' }}
            />
            <span>{cfg?.label ?? item.value ?? key}</span>
          </div>
        )
      })}
    </div>
  )
}

export { ChartContainer, ChartTooltip, ChartTooltipContent, ChartLegend, ChartLegendContent }
