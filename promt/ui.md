# TASK
Build a clean, light-themed SaaS analytics UI in my existing Vite + React + TypeScript project, using React Router and shadcn/ui (already installed). Follow my design tokens, components and formatters exactly. Do not invent your own styles or colors.

# STACK RULES
- Vite + React Router (`react-router-dom`). Do NOT use Next.js conventions (no "use client", no `next/link`, no `next/image`).
- Use `NavLink`/`Link` from `react-router-dom`.
- Use shadcn/ui components only. Add any missing ones with `npx shadcn@latest add <name>`.
- Charts use shadcn's Chart component (Recharts under the hood): `npx shadcn@latest add chart`.
- Use Tailwind classes and shadcn CSS variables only. No hardcoded hex values in components.
- Use lucide-react for icons.

# ROUTES
Create these routes inside one shared layout (sidebar + content):
- `/` redirects to `/home`
- `/home`
- `/history`
- `/dashboard`
- `/profile`
- A simple 404 page for anything else

# LAYOUT (Sidebar)
Use the shadcn Sidebar component:
https://ui.shadcn.com/docs/components/base/sidebar
- Structure: `SidebarProvider` > `AppSidebar` + `SidebarInset`.
- Sidebar has a header (logo + app name), a group with 4 menu items (Home, History, Dashboard, Profile), and a footer (user avatar, name, email).
- Highlight the active route using `NavLink`'s active state.
- Collapsible to icon mode. Add `SidebarTrigger` in a top bar inside `SidebarInset`, with a breadcrumb showing the current page.
- Must be responsive: the sidebar becomes a sheet on mobile.

# PAGES

## /home
- Greeting header, e.g. "Welcome back, {name}".
- Row of 4 KPI cards (Revenue, Active Users, Conversion Rate, Churn) with a value and a +/- percentage badge.
- One small Area Chart and a "Recent activity" list.

## /dashboard
- Same 4 KPI cards at the top.
- Area Chart: https://ui.shadcn.com/charts/area#charts (visitors/revenue over time) with a time-range Select (7d / 30d / 90d).
- Bar Chart: https://ui.shadcn.com/charts/bar#charts (revenue by plan or channel).
- Line Chart: https://ui.shadcn.com/charts/line#charts (conversion or MRR trend).
- Each chart sits in a `Card` with a title, a description and a `ChartContainer`, using `ChartTooltip` and `ChartLegend`.
- Use `--chart-1` ... `--chart-5` colors through `ChartConfig`.
- Grid: 1 column on mobile, 2 columns on `lg`, with the area chart spanning full width.

## /history
- Page header with a search Input and a date-range filter.
- Data table (shadcn Table, optionally TanStack Table) with columns: Date, Event, Status (Badge), Amount, Actions.
- Sorting, pagination, and an empty state.

## /profile
- Tabs: Account, Security, Notifications.
- Account: avatar, name, email, role, Save button (react-hook-form + zod validation).
- Security: change-password form.
- Notifications: Switch toggles.

# DATA
- Put mock data in `src/lib/mock-data.ts`, typed with TypeScript interfaces. Keep it easy to swap for an API later.
- Show a Skeleton loading state on cards and charts.

# DESIGN TOKENS (use exactly these)
{{ PASTE YOUR COLORS HERE: background, foreground, primary, secondary, muted, accent, border, ring, chart-1..chart-5, radius }}

# COMPONENT & CODE STYLE
{{ PASTE YOUR COMPONENT EXAMPLES OR STYLE RULES HERE: button variants, card style, spacing, font }}

# FORMATTERS (use everywhere, do not write inline formatting)
Put them in `src/lib/format.ts` and reuse them:
{{ PASTE YOUR FORMATTERS HERE: currency, number, percent, date }}

# FOLDER STRUCTURE
src/
  components/
    app-sidebar.tsx
    layout.tsx
    kpi-card.tsx
    charts/ (area-chart.tsx, bar-chart.tsx, line-chart.tsx)
  pages/ (home.tsx, history.tsx, dashboard.tsx, profile.tsx,