import { toDateInputValue } from './format'

export type KpiFormat = 'currency' | 'number' | 'percent'

export interface KpiMetric {
  id: string
  label: string
  value: number
  format: KpiFormat
  change: number
  goodWhen: 'up' | 'down'
}

export type ActivityType = 'subscription' | 'payment' | 'user' | 'alert'

export interface ActivityItem {
  id: string
  title: string
  description: string
  timestamp: string
  type: ActivityType
  amount?: number
}

export interface HomeRevenuePoint {
  date: string
  revenue: number
}

export type TimeRange = '7d' | '30d' | '90d'

export interface TimeRangeOption {
  value: TimeRange
  label: string
}

export interface AreaDataPoint {
  date: string
  visitors: number
  revenue: number
}

export interface BarDataPoint {
  plan: string
  revenue: number
}

export interface LineDataPoint {
  date: string
  mrr: number
  target: number
}

export type HistoryStatus = 'completed' | 'pending' | 'failed' | 'refunded'

export interface HistoryEvent {
  id: string
  date: string
  event: string
  status: HistoryStatus
  amount: number
}

export interface NotificationPreference {
  id: string
  title: string
  description: string
  enabled: boolean
}

export const kpiMetrics: KpiMetric[] = [
  {
    id: 'revenue',
    label: 'Revenue',
    value: 128450,
    format: 'currency',
    change: 12.5,
    goodWhen: 'up',
  },
  {
    id: 'active-users',
    label: 'Active Users',
    value: 8942,
    format: 'number',
    change: 8.2,
    goodWhen: 'up',
  },
  {
    id: 'conversion-rate',
    label: 'Conversion Rate',
    value: 4.8,
    format: 'percent',
    change: 0.6,
    goodWhen: 'up',
  },
  {
    id: 'churn',
    label: 'Churn',
    value: 1.9,
    format: 'percent',
    change: -0.3,
    goodWhen: 'down',
  },
]

export const homeRevenueData: HomeRevenuePoint[] = [
  { date: '2026-07-01', revenue: 28400 },
  { date: '2026-08-01', revenue: 31200 },
  { date: '2026-09-01', revenue: 29800 },
  { date: '2026-10-01', revenue: 35600 },
  { date: '2026-11-01', revenue: 38900 },
  { date: '2026-12-01', revenue: 42100 },
]

export const recentActivity: ActivityItem[] = [
  {
    id: 'act_01',
    title: 'Enterprise plan upgraded',
    description: 'Acme Corp moved from Scale to Enterprise.',
    timestamp: '2026-12-17T09:42:00',
    type: 'subscription',
    amount: 2400,
  },
  {
    id: 'act_02',
    title: 'Payout processed',
    description: 'Weekly payout sent to the operating account.',
    timestamp: '2026-12-16T16:15:00',
    type: 'payment',
    amount: 18450,
  },
  {
    id: 'act_03',
    title: 'New team member invited',
    description: 'Priya Nair was invited as an Analyst.',
    timestamp: '2026-12-16T11:08:00',
    type: 'user',
  },
  {
    id: 'act_04',
    title: 'Usage threshold reached',
    description: 'Growth workspace is at 85% of its monthly events.',
    timestamp: '2026-12-15T14:30:00',
    type: 'alert',
  },
  {
    id: 'act_05',
    title: 'Invoice paid',
    description: 'Northwind Labs paid invoice #INV-2048.',
    timestamp: '2026-12-15T10:02:00',
    type: 'payment',
    amount: 890,
  },
]

export const timeRangeOptions: TimeRangeOption[] = [
  { value: '7d', label: 'Last 7 days' },
  { value: '30d', label: 'Last 30 days' },
  { value: '90d', label: 'Last 90 days' },
]

const DASHBOARD_END_DATE = new Date(2026, 11, 17)

const rangeSpecs: Record<
  TimeRange,
  { points: number; stepDays: number; visitorsBase: number; revenueBase: number }
> = {
  '7d': { points: 7, stepDays: 1, visitorsBase: 3600, revenueBase: 12400 },
  '30d': { points: 10, stepDays: 3, visitorsBase: 4100, revenueBase: 15200 },
  '90d': { points: 13, stepDays: 7, visitorsBase: 5200, revenueBase: 20500 },
}

function buildAreaData(range: TimeRange): AreaDataPoint[] {
  const spec = rangeSpecs[range]
  const points: AreaDataPoint[] = []

  for (let index = spec.points - 1; index >= 0; index -= 1) {
    const date = new Date(DASHBOARD_END_DATE)
    date.setDate(date.getDate() - index * spec.stepDays)

    const step = spec.points - 1 - index
    const visitorWave = Math.sin(step * 0.9) * 0.08 + (step / spec.points) * 0.22
    const revenueWave = Math.cos(step * 0.7) * 0.06 + (step / spec.points) * 0.3

    const visitors = Math.round(spec.visitorsBase * (1 + visitorWave + (step % 3) * 0.015))
    const revenue = Math.round(spec.revenueBase * (1 + revenueWave + (step % 2) * 0.025))

    points.push({
      date: toDateInputValue(date),
      visitors,
      revenue,
    })
  }

  return points
}

export const dashboardAreaData: Record<TimeRange, AreaDataPoint[]> = {
  '7d': buildAreaData('7d'),
  '30d': buildAreaData('30d'),
  '90d': buildAreaData('90d'),
}

export const revenueByPlanData: BarDataPoint[] = [
  { plan: 'Starter', revenue: 18200 },
  { plan: 'Growth', revenue: 46500 },
  { plan: 'Scale', revenue: 32400 },
  { plan: 'Enterprise', revenue: 31350 },
]

export const mrrTrendData: LineDataPoint[] = [
  { date: '2026-01-01', mrr: 68200, target: 70000 },
  { date: '2026-02-01', mrr: 71400, target: 74000 },
  { date: '2026-03-01', mrr: 74900, target: 78000 },
  { date: '2026-04-01', mrr: 78600, target: 82000 },
  { date: '2026-05-01', mrr: 83100, target: 86000 },
  { date: '2026-06-01', mrr: 87900, target: 91000 },
  { date: '2026-07-01', mrr: 92400, target: 96000 },
  { date: '2026-08-01', mrr: 98200, target: 101000 },
  { date: '2026-09-01', mrr: 104300, target: 106000 },
  { date: '2026-10-01', mrr: 111800, target: 113000 },
  { date: '2026-11-01', mrr: 119600, target: 120000 },
  { date: '2026-12-01', mrr: 128450, target: 127000 },
]

export const historyEvents: HistoryEvent[] = [
  { id: 'EVT-1048', date: '2026-12-16', event: 'Enterprise plan upgraded', status: 'completed', amount: 2400 },
  { id: 'EVT-1047', date: '2026-12-16', event: 'Invoice paid', status: 'completed', amount: 890 },
  { id: 'EVT-1046', date: '2026-12-15', event: 'Seat expansion', status: 'completed', amount: 360 },
  { id: 'EVT-1045', date: '2026-12-14', event: 'Annual renewal', status: 'pending', amount: 5880 },
  { id: 'EVT-1044', date: '2026-12-13', event: 'Payment failed', status: 'failed', amount: 149 },
  { id: 'EVT-1043', date: '2026-12-12', event: 'Subscription payment', status: 'completed', amount: 299 },
  { id: 'EVT-1042', date: '2026-12-11', event: 'Refund issued', status: 'refunded', amount: 149 },
  { id: 'EVT-1041', date: '2026-12-10', event: 'Growth plan upgraded', status: 'completed', amount: 600 },
  { id: 'EVT-1040', date: '2026-12-09', event: 'Credit purchase', status: 'completed', amount: 120 },
  { id: 'EVT-1039', date: '2026-12-08', event: 'Subscription payment', status: 'completed', amount: 299 },
  { id: 'EVT-1038', date: '2026-12-06', event: 'Invoice paid', status: 'completed', amount: 1240 },
  { id: 'EVT-1037', date: '2026-12-04', event: 'Seat expansion', status: 'pending', amount: 240 },
  { id: 'EVT-1036', date: '2026-12-02', event: 'Payment failed', status: 'failed', amount: 99 },
  { id: 'EVT-1035', date: '2026-11-30', event: 'Annual renewal', status: 'completed', amount: 3588 },
  { id: 'EVT-1034', date: '2026-11-27', event: 'Subscription payment', status: 'completed', amount: 299 },
  { id: 'EVT-1033', date: '2026-11-24', event: 'Refund issued', status: 'refunded', amount: 89 },
  { id: 'EVT-1032', date: '2026-11-21', event: 'Growth plan upgraded', status: 'completed', amount: 600 },
  { id: 'EVT-1031', date: '2026-11-18', event: 'Invoice paid', status: 'completed', amount: 760 },
  { id: 'EVT-1030', date: '2026-11-14', event: 'Credit purchase', status: 'completed', amount: 120 },
  { id: 'EVT-1029', date: '2026-11-10', event: 'Subscription payment', status: 'pending', amount: 299 },
  { id: 'EVT-1028', date: '2026-11-04', event: 'Annual renewal', status: 'completed', amount: 2148 },
  { id: 'EVT-1027', date: '2026-10-28', event: 'Seat expansion', status: 'completed', amount: 360 },
  { id: 'EVT-1026', date: '2026-10-20', event: 'Payment failed', status: 'failed', amount: 149 },
  { id: 'EVT-1025', date: '2026-10-12', event: 'Subscription payment', status: 'completed', amount: 299 },
  { id: 'EVT-1024', date: '2026-10-03', event: 'Invoice paid', status: 'completed', amount: 540 },
  { id: 'EVT-1023', date: '2026-09-25', event: 'Credit purchase', status: 'completed', amount: 120 },
]

export const notificationPreferences: NotificationPreference[] = [
  {
    id: 'weekly-digest',
    title: 'Weekly performance digest',
    description: 'Get a summary of revenue, active users, and conversion every Monday.',
    enabled: true,
  },
  {
    id: 'product-updates',
    title: 'Product updates',
    description: 'Hear about new analytics features and improvements.',
    enabled: true,
  },
  {
    id: 'billing-receipts',
    title: 'Billing receipts',
    description: 'Receive an email whenever an invoice is paid or a payment fails.',
    enabled: true,
  },
  {
    id: 'security-alerts',
    title: 'Security alerts',
    description: 'Be notified about new sign-ins and changes to account security.',
    enabled: true,
  },
  {
    id: 'usage-reminders',
    title: 'Usage threshold reminders',
    description: 'Alert me when a workspace reaches 80% of its monthly events.',
    enabled: false,
  },
]
