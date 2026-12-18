import { Skeleton } from '@/components/ui/skeleton'
import { cn } from '@/lib/utils'

export default function ChartSkeleton({ className }: { className?: string }) {
  return (
    <div className={cn('flex h-[260px] w-full items-end gap-3 px-1 pb-6', className)}>
      {[45, 68, 52, 80, 62, 90, 72].map((height, index) => (
        <Skeleton key={index} className="flex-1 rounded-t-md" style={{ height: `${height}%` }} />
      ))}
    </div>
  )
}
