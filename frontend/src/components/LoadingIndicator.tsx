export default function LoadingIndicator({
  label = 'Thinking…',
  className = '',
}: {
  label?: string
  className?: string
}) {
  return (
    <div className={`flex items-center gap-2 text-sm text-muted-foreground ${className}`} role="status">
      <span className="flex items-center gap-1" aria-hidden="true">
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blue-600 [animation-delay:-0.3s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blue-600 [animation-delay:-0.15s]" />
        <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-blue-600" />
      </span>
      <span>{label}</span>
    </div>
  )
}
