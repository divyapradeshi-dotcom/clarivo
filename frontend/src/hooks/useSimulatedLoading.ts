import { useEffect, useState } from 'react'

/**
 * Simulates an initial data fetch so the Skeleton loading states are visible.
 * Replace with real query loading state when swapping mock data for an API.
 */
export function useSimulatedLoading(delay = 650): boolean {
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    const timer = window.setTimeout(() => setIsLoading(false), delay)
    return () => window.clearTimeout(timer)
  }, [delay])

  return isLoading
}
