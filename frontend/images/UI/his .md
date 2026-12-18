refer @history.png

refer this code <!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>History — Clariva Text-to-SQL</title>
    <!-- Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Google Fonts: Inter & JetBrains Mono -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
                        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
                    },
                    colors: {
                        clariva: {
                            primary: '#005F85',
                            'primary-hover': '#004D6B',
                            light: '#e0f2fe',
                            sky: '#38bdf8',
                            heading: '#1e293b',
                            text: '#475569',
                            muted: '#64748b',
                            bg: '#f8fafc',
                            border: '#e2e8f0',
                        }
                    }
                }
            }
        }
    </script>
    <style>
        /* Subtle custom scrollbar */
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #f8fafc; }
        ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 9999px; }
        ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }

        /* Smooth fade-up animation */
        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(8px); }
            to { opacity: 1; transform: translateY(0); }
        }
        .animate-fade-up {
            animation: fadeUp 0.25s ease-out forwards;
        }

        /* SQL Syntax Highlighting Colors */
        .sql-kw { color: #005F85; font-weight: 500; }
        .sql-fn { color: #7c3aed; }
        .sql-str { color: #059669; }
        .sql-num { color: #d97706; }
    </style>
</head>
<body class="bg-clariva-bg text-clariva-text font-sans antialiased h-screen overflow-hidden flex">

    <!-- Mobile Sidebar Backdrop -->
    <div id="sidebarBackdrop" class="fixed inset-0 bg-slate-900/40 backdrop-blur-[1px] z-30 hidden lg:hidden" onclick="toggleSidebar(false)"></div>

    <!-- Fixed Left Sidebar Navigation -->
    <aside id="sidebar" class="fixed inset-y-0 left-0 z-40 w-64 bg-white border-r border-clariva-border flex flex-col transform -translate-x-full lg:translate-x-0 transition-transform duration-200 ease-in-out">
        <!-- Brand Logo Header -->
        <div class="h-16 px-5 flex items-center justify-between border-b border-slate-100 shrink-0">
            <a href="clariva_ask.html" class="flex items-center gap-2.5 group focus:outline-none">
                <!-- Custom Clariva SVG Logo (Light blue chat bubble flowing into database cylinder) -->
                <svg class="w-9 h-9 shrink-0 transition-transform duration-200 group-hover:scale-105" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <defs>
                        <linearGradient id="clarivaBubbleGrad" x1="4" y1="8" x2="46" y2="48" gradientUnits="userSpaceOnUse">
                            <stop offset="0%" stop-color="#7dd3fc"/>
                            <stop offset="100%" stop-color="#0ea5e9"/>
                        </linearGradient>
                        <linearGradient id="clarivaDbGrad" x1="30" y1="22" x2="60" y2="56" gradientUnits="userSpaceOnUse">
                            <stop offset="0%" stop-color="#38bdf8"/>
                            <stop offset="100%" stop-color="#0284c7"/>
                        </linearGradient>
                    </defs>
                    <!-- Chat Bubble -->
                    <rect x="4" y="10" width="40" height="29" rx="7" fill="url(#clarivaBubbleGrad)"/>
                    <path d="M12 38L9 47L21 38H12Z" fill="#0ea5e9"/>
                    <!-- Query Prompt Lines -->
                    <rect x="11" y="17" width="20" height="2.6" rx="1.3" fill="white" fill-opacity="0.95"/>
                    <rect x="11" y="23" width="14" height="2.6" rx="1.3" fill="white" fill-opacity="0.95"/>
                    <rect x="11" y="29" width="11" height="2.6" rx="1.3" fill="white" fill-opacity="0.95"/>
                    <!-- Database Cylinder -->
                    <path d="M32 30V48C32 51.866 38.268 55 46 55C53.732 55 60 51.866 60 48V30H32Z" fill="url(#clarivaDbGrad)" stroke="white" stroke-width="1.5"/>
                    <ellipse cx="46" cy="30" rx="14" ry="6" fill="#7dd3fc" stroke="white" stroke-width="1.5"/>
                    <!-- Cylinder Rings -->
                    <path d="M32 38.5C32 42.366 38.268 45.5 46 45.5C53.732 45.5 60 42.366 60 38.5" stroke="white" stroke-width="1.6" stroke-linecap="round"/>
                    <path d="M32 46.5C32 50.366 38.268 53.5 46 53.5C53.732 53.5 60 50.366 60 46.5" stroke="white" stroke-width="1.2" stroke-opacity="0.7" stroke-linecap="round"/>
                    <!-- Connecting Data Flow Lines -->
                    <path d="M25 24.3C29 24.3 30 34 38 35" stroke="white" stroke-width="2" stroke-linecap="round"/>
                    <circle cx="38.5" cy="35" r="2.2" fill="white"/>
                    <path d="M22 30.3C27 30.3 29 42.5 39 42.5" stroke="white" stroke-width="2" stroke-linecap="round"/>
                    <circle cx="39.5" cy="42.5" r="2.2" fill="white"/>
                </svg>
                <span class="text-xl font-bold tracking-tight text-clariva-heading">Clariva</span>
            </a>
            <!-- Mobile Close Button -->
            <button onclick="toggleSidebar(false)" class="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close sidebar">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
        </div>

        <!-- Navigation Links -->
        <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
            <a href="clariva_ask.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
                <span>Ask</span>
            </a>

            <!-- Active History Link -->
            <a href="clariva_history.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold bg-[#005F85]/10 text-[#005F85] border border-[#005F85]/20 transition-colors">
                <svg class="w-5 h-5 shrink-0 text-[#005F85]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                <span>History</span>
            </a>

            <div class="pt-3 mt-3 border-t border-slate-100">
                <p class="px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Account</p>
                <a href="clariva_profile.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                    <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
                    <span>Profile</span>
                </a>
            </div>
        </nav>

        <!-- Sidebar Bottom: Compact User Card with Sign Out Icon -->
        <div class="p-3 border-t border-slate-100 shrink-0">
            <div class="flex items-center gap-2.5 p-2 rounded-xl bg-slate-50 border border-slate-100">
                <img src="https://placehold.co/80x80/e0f2fe/0284c7?text=AR" alt="Alex Rivera" class="w-9 h-9 rounded-full object-cover ring-2 ring-sky-200 shrink-0">
                <div class="min-w-0 flex-1">
                    <p class="text-sm font-semibold text-clariva-heading truncate">Alex Rivera</p>
                    <p class="text-xs text-clariva-muted truncate">alex.rivera@clariva.io</p>
                </div>
                <button type="button" onclick="openSignOutModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors shrink-0" title="Sign Out" aria-label="Sign Out">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
                </button>
            </div>
        </div>
    </aside>

    <!-- Main Content Area -->
    <div class="flex-1 lg:pl-64 flex flex-col min-w-0 h-screen">

        <!-- Top Mobile Header Bar -->
        <header class="lg:hidden h-14 px-4 bg-white/95 backdrop-blur border-b border-clariva-border flex items-center justify-between shrink-0 z-20">
            <button onclick="toggleSidebar(true)" class="p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100" aria-label="Open menu">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"/></svg>
            </button>
            <span class="text-base font-bold text-clariva-heading tracking-tight">Clariva</span>
            <a href="clariva_profile.html" class="shrink-0">
                <img src="https://placehold.co/64x64/e0f2fe/0284c7?text=AR" alt="Alex Rivera" class="w-8 h-8 rounded-full object-cover ring-1 ring-sky-200">
            </a>
        </header>

        <!-- Scrollable History Container -->
        <main class="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-7 sm:py-9">
            <div class="max-w-4xl mx-auto w-full space-y-6">

                <!-- Page Heading -->
                <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                    <div>
                        <h1 class="text-2xl sm:text-3xl font-bold text-clariva-heading tracking-tight">Your History</h1>
                        <p class="text-sm sm:text-[15px] text-clariva-text mt-1">
                            Pick up right where you left off — every question you asked, saved and ready to re-run.
                        </p>
                    </div>
                    <a href="clariva_ask.html" class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#005F85] hover:bg-[#004D6B] text-white text-sm font-semibold shadow-sm transition-colors shrink-0">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4"/></svg>
                        <span>Ask a question</span>
                    </a>
                </div>

                <!-- Search & Filter Toolbar -->
                <section class="bg-white rounded-2xl border border-clariva-border shadow-sm p-3.5 sm:p-4">
                    <div class="flex flex-col md:flex-row items-stretch md:items-center gap-3">
                        <!-- Real-time Search Input -->
                        <div class="relative flex-1 min-w-0">
                            <svg class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
                            <input
                                id="searchInput"
                                type="text"
                                oninput="renderHistory()"
                                placeholder="Search your past questions..."
                                class="w-full pl-10 pr-4 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm text-clariva-heading placeholder-slate-400 focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 transition-all"
                            >
                        </div>

                        <!-- Database Filter Dropdown -->
                        <div class="flex items-center gap-2.5 shrink-0">
                            <div class="relative flex-1 sm:flex-initial">
                                <select
                                    id="dbFilter"
                                    onchange="renderHistory()"
                                    aria-label="Filter by database"
                                    class="w-full sm:w-48 appearance-none pl-3.5 pr-9 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm font-medium text-clariva-heading focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 cursor-pointer transition-all"
                                >
                                    <option value="all">All databases</option>
                                    <option value="production_db">production_db</option>
                                    <option value="analytics_warehouse">analytics_warehouse</option>
                                    <option value="sales_crm">sales_crm</option>
                                </select>
                                <svg class="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>
                            </div>

                            <!-- Starred Quick Toggle -->
                            <button
                                id="starredOnlyBtn"
                                type="button"
                                onclick="toggleStarredFilter()"
                                class="inline-flex items-center gap-1.5 px-3 py-2.5 rounded-xl border border-clariva-border bg-white hover:bg-slate-50 text-sm font-medium text-clariva-muted transition-colors shrink-0"
                                title="Show starred only"
                            >
                                <svg id="starredFilterIcon" class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"/></svg>
                                <span class="hidden sm:inline">Starred</span>
                            </button>

                            <!-- Clear Filters Button -->
                            <button
                                id="clearFiltersBtn"
                                type="button"
                                onclick="clearFilters()"
                                class="hidden px-3 py-2.5 rounded-xl text-sm font-semibold text-[#005F85] hover:bg-[#005F85]/10 transition-colors shrink-0"
                            >
                                Clear filters
                            </button>
                        </div>
                    </div>
                </section>

                <!-- Grouped History List -->
                <div id="historyContainer" class="space-y-7 pb-8"></div>

                <!-- Empty State (Shown when search/filter returns no results) -->
                <section id="emptyState" class="hidden bg-white rounded-2xl border border-clariva-border shadow-sm p-10 sm:p-14 text-center animate-fade-up">
                    <div class="w-12 h-12 rounded-2xl bg-[#005F85]/10 text-[#005F85] flex items-center justify-center mx-auto mb-4">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
                    </div>
                    <h2 class="text-lg font-bold text-clariva-heading">No matching questions found</h2>
                    <p class="text-sm text-clariva-muted mt-1 max-w-sm mx-auto">
                        We couldn't find any past queries matching your current search or database filter.
                    </p>
                    <button type="button" onclick="clearFilters()" class="mt-5 inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-[#005F85] hover:bg-[#004D6B] text-white text-sm font-semibold transition-colors">
                        Clear filters
                    </button>
                </section>

            </div>
        </main>
    </div>

    <!-- Re-run Preview Modal -->
    <div id="rerunModal" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]">
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-lg w-full overflow-hidden animate-fade-up">
            <div class="px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                <div class="min-w-0">
                    <h3 class="text-base font-bold text-clariva-heading truncate">Re-run query</h3>
                    <p id="rerunDbLabel" class="text-xs font-mono text-clariva-muted mt-0.5">production_db</p>
                </div>
                <button type="button" onclick="closeRerunModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
            </div>
            <div class="p-6 space-y-4">
                <div>
                    <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">Question</p>
                    <p id="rerunQuestion" class="text-sm sm:text-[15px] font-semibold text-clariva-heading"></p>
                </div>
                <div class="rounded-xl bg-slate-50 border border-slate-200 overflow-hidden">
                    <div class="px-3.5 py-2 border-b border-slate-200 bg-slate-100/70">
                        <span class="text-[11px] font-mono font-semibold text-clariva-muted uppercase tracking-wider">SQL Preview</span>
                    </div>
                    <pre id="rerunSql" class="p-3.5 text-xs font-mono leading-relaxed text-clariva-heading overflow-x-auto"></pre>
                </div>
            </div>
            <div class="px-6 py-4 bg-slate-50/70 border-t border-slate-100 flex items-center justify-end gap-2.5">
                <button type="button" onclick="closeRerunModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">
                    Cancel
                </button>
                <a href="clariva_ask.html" class="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] transition-colors">
                    <span>Open in Ask</span>
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
                </a>
            </div>
        </div>
    </div>

    <!-- Sign Out Confirmation Modal -->
    <div id="signOutModal" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]">
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-sm w-full p-6 space-y-5">
            <div class="flex items-start gap-3.5">
                <div class="w-10 h-10 rounded-full bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center shrink-0">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
                </div>
                <div>
                    <h3 class="text-base font-bold text-clariva-heading">Sign out of Clariva?</h3>
                    <p class="text-sm text-clariva-muted mt-1">You will need to sign back in to access your queries and connected data sources.</p>
                </div>
            </div>
            <div class="flex items-center justify-end gap-2.5">
                <button type="button" onclick="closeSignOutModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">
                    Stay Signed In
                </button>
                <button type="button" onclick="confirmSignOut()" class="px-4 py-2 rounded-xl text-sm font-semibold text-white bg-rose-600 hover:bg-rose-700 transition-colors">
                    Sign Out
                </button>
            </div>
        </div>
    </div>

    <!-- Toast Notification -->
    <div id="toast" class="fixed bottom-5 right-5 z-50 transform translate-y-12 opacity-0 transition-all duration-300 pointer-events-none">
        <div class="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-clariva-heading text-white text-sm font-medium shadow-lg">
            <span class="w-2 h-2 rounded-full bg-clariva-sky shrink-0"></span>
            <span id="toastMessage">Done</span>
        </div>
    </div>

    <script>
        // Sample History Data grouped by date
        let historyItems = [
            {
                id: 1,
                group: 'Today',
                question: 'Top 10 customers by revenue over the last 12 months',
                db: 'production_db',
                timestamp: '2:14 PM',
                rows: '10 rows',
                starred: true,
                sql: `SELECT c.company_name AS customer,
       c.region,
       COUNT(o.id) AS orders,
       ROUND(SUM(o.total_amount), 2) AS total_revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'completed'
GROUP BY c.company_name, c.region
ORDER BY total_revenue DESC
LIMIT 10;`
            },
            {
                id: 2,
                group: 'Today',
                question: 'Monthly signups this year broken down by Pro plan',
                db: 'analytics_warehouse',
                timestamp: '11:42 AM',
                rows: '6 rows',
                starred: false,
                sql: `SELECT TO_CHAR(created_at, 'Mon YYYY') AS month,
       COUNT(*) AS signups,
       COUNT(*) FILTER (WHERE plan = 'pro') AS pro_signups
FROM users
WHERE created_at >= DATE_TRUNC('year', CURRENT_DATE)
GROUP BY month, DATE_TRUNC('month', created_at)
ORDER BY DATE_TRUNC('month', created_at);`
            },
            {
                id: 3,
                group: 'Yesterday',
                question: 'Average order value by region',
                db: 'production_db',
                timestamp: '4:55 PM',
                rows: '4 rows',
                starred: true,
                sql: `SELECT c.region,
       COUNT(o.id) AS total_orders,
       ROUND(AVG(o.total_amount), 2) AS avg_order_value
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'completed'
GROUP BY c.region
ORDER BY avg_order_value DESC;`
            },
            {
                id: 4,
                group: 'Yesterday',
                question: 'Open enterprise deals expected to close this quarter',
                db: 'sales_crm',
                timestamp: '10:18 AM',
                rows: '14 rows',
                starred: false,
                sql: `SELECT account_name,
       owner_name,
       stage,
       deal_value,
       expected_close_date
FROM opportunities
WHERE segment = 'Enterprise'
  AND stage NOT IN ('Closed Won', 'Closed Lost')
ORDER BY deal_value DESC;`
            },
            {
                id: 5,
                group: 'Earlier this week',
                question: 'Churn rate by plan tier last quarter',
                db: 'analytics_warehouse',
                timestamp: 'Dec 15, 3:20 PM',
                rows: '4 rows',
                starred: false,
                sql: `SELECT plan_tier,
       COUNT(*) FILTER (WHERE status = 'churned') AS churned_accounts,
       ROUND(
         100.0 * COUNT(*) FILTER (WHERE status = 'churned') / COUNT(*),
         2
       ) AS churn_rate_pct
FROM subscriptions
WHERE billing_quarter = '2026-Q3'
GROUP BY plan_tier
ORDER BY churn_rate_pct ASC;`
            },
            {
                id: 6,
                group: 'Earlier this week',
                question: 'Which sales reps hit over 110% of their quota?',
                db: 'sales_crm',
                timestamp: 'Dec 14, 9:05 AM',
                rows: '7 rows',
                starred: false,
                sql: `SELECT rep_name,
       region,
       ROUND(SUM(closed_amount), 2) AS total_closed,
       ROUND(100.0 * SUM(closed_amount) / quota, 1) AS quota_attainment
FROM sales_performance
GROUP BY rep_name, region, quota
HAVING 100.0 * SUM(closed_amount) / quota > 110
ORDER BY quota_attainment DESC;`
            }
        ];

        const GROUP_ORDER = ['Today', 'Yesterday', 'Earlier this week'];
        let starredOnly = false;
        const expandedSqlIds = new Set();

        const DB_DOT_COLORS = {
            production_db: 'bg-emerald-500',
            analytics_warehouse: 'bg-sky-500',
            sales_crm: 'bg-indigo-500'
        };

        // Light SQL syntax highlighter
        function highlightSQL(sql) {
            const keywords = /\b(SELECT|FROM|JOIN|ON|WHERE|GROUP BY|HAVING|ORDER BY|LIMIT|AS|AND|OR|DESC|ASC|FILTER|NOT|IN|DATE_TRUNC|CURRENT_DATE)\b/g;
            const functions = /\b(COUNT|SUM|AVG|ROUND|TO_CHAR)\b/g;
            const strings = /('[^']*')/g;
            const numbers = /\b(\d+(?:\.\d+)?)\b/g;

            return sql
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(strings, '<span class="sql-str">$1</span>')
                .replace(keywords, '<span class="sql-kw">$1</span>')
                .replace(functions, '<span class="sql-fn">$1</span>')
                .replace(numbers, '<span class="sql-num">$1</span>');
        }

        function escapeHtml(str) {
            return String(str)
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
        }

        // Toggle starred-only filter
        function toggleStarredFilter() {
            starredOnly = !starredOnly;
            const btn = document.getElementById('starredOnlyBtn');
            const icon = document.getElementById('starredFilterIcon');
            if (starredOnly) {
                btn.classList.add('bg-amber-50', 'border-amber-200', 'text-amber-700');
                btn.classList.remove('bg-white', 'border-clariva-border', 'text-clariva-muted');
                icon.setAttribute('fill', 'currentColor');
            } else {
                btn.classList.remove('bg-amber-50', 'border-amber-200', 'text-amber-700');
                btn.classList.add('bg-white', 'border-clariva-border', 'text-clariva-muted');
                icon.setAttribute('fill', 'none');
            }
            renderHistory();
        }

        // Clear search, database dropdown, and starred filter
        function clearFilters() {
            document.getElementById('searchInput').value = '';
            document.getElementById('dbFilter').value = 'all';
            if (starredOnly) toggleStarredFilter();
            else renderHistory();
        }

        // Render grouped history cards based on active filters
        function renderHistory() {
            const query = document.getElementById('searchInput').value.trim().toLowerCase();
            const db = document.getElementById('dbFilter').value;
            const container = document.getElementById('historyContainer');
            const emptyState = document.getElementById('emptyState');
            const clearBtn = document.getElementById('clearFiltersBtn');

            const hasActiveFilter = query !== '' || db !== 'all' || starredOnly;
            clearBtn.classList.toggle('hidden', !hasActiveFilter);

            const filtered = historyItems.filter(item => {
                const matchesQuery = !query || item.question.toLowerCase().includes(query) || item.sql.toLowerCase().includes(query);
                const matchesDb = db === 'all' || item.db === db;
                const matchesStar = !starredOnly || item.starred;
                return matchesQuery && matchesDb && matchesStar;
            });

            if (filtered.length === 0) {
                container.innerHTML = '';
                emptyState.classList.remove('hidden');
                return;
            }

            emptyState.classList.add('hidden');

            const html = GROUP_ORDER.map(groupName => {
                const items = filtered.filter(i => i.group === groupName);
                if (items.length === 0) return '';

                const cards = items.map(item => {
                    const isExpanded = expandedSqlIds.has(item.id);
                    const dotColor = DB_DOT_COLORS[item.db] || 'bg-slate-400';

                    return `
                        <article class="bg-white rounded-2xl border border-clariva-border shadow-sm hover:border-[#005F85]/35 transition-all overflow-hidden animate-fade-up">
                            <div class="p-4 sm:p-5">
                                <div class="flex flex-col sm:flex-row sm:items-start justify-between gap-3">
                                    <!-- Question & Metadata -->
                                    <div class="min-w-0 flex-1 space-y-2">
                                        <h3 class="text-sm sm:text-[15px] font-semibold text-clariva-heading leading-snug">
                                            ${escapeHtml(item.question)}
                                        </h3>
                                        <div class="flex flex-wrap items-center gap-2 text-xs text-clariva-muted">
                                            <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-50 border border-slate-200 font-mono text-[11px] font-medium text-clariva-heading">
                                                <span class="w-1.5 h-1.5 rounded-full ${dotColor}"></span>
                                                ${escapeHtml(item.db)}
                                            </span>
                                            <span class="inline-flex items-center gap-1">
                                                <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                                                ${escapeHtml(item.timestamp)}
                                            </span>
                                            <span class="text-slate-300">•</span>
                                            <span>${escapeHtml(item.rows)}</span>
                                        </div>
                                    </div>

                                    <!-- Quick Action Buttons -->
                                    <div class="flex flex-wrap items-center gap-2 shrink-0">
                                        <button type="button" onclick="toggleSql(${item.id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-clariva-muted hover:text-[#005F85] hover:bg-[#005F85]/5 border border-slate-200 hover:border-[#005F85]/30 transition-colors">
                                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4"/></svg>
                                            <span>${isExpanded ? 'Hide SQL' : 'View SQL'}</span>
                                        </button>

                                        <button type="button" onclick="openRerunModal(${item.id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] shadow-sm transition-colors">
                                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"/></svg>
                                            <span>Re-run</span>
                                        </button>

                                        <button type="button" onclick="toggleStar(${item.id})" class="p-1.5 rounded-xl border transition-colors ${item.starred ? 'text-amber-500 bg-amber-50 border-amber-200' : 'text-slate-400 hover:text-amber-500 hover:bg-amber-50 border-transparent hover:border-amber-200'}" title="${item.starred ? 'Unstar' : 'Star query'}" aria-label="Toggle star">
                                            <svg class="w-4 h-4" fill="${item.starred ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"/></svg>
                                        </button>

                                        <button type="button" onclick="deleteItem(${item.id})" class="p-1.5 rounded-xl text-slate-400 hover:text-rose-600 hover:bg-rose-50 border border-transparent hover:border-rose-200 transition-colors" title="Delete from history" aria-label="Delete query">
                                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                                        </button>
                                    </div>
                                </div>

                                <!-- Expandable SQL Block -->
                                ${isExpanded ? `
                                    <div class="mt-4 rounded-xl bg-slate-50 border border-slate-200 overflow-hidden">
                                        <div class="flex items-center justify-between px-3.5 py-2 border-b border-slate-200 bg-slate-100/70">
                                            <span class="text-[11px] font-mono font-semibold text-clariva-muted uppercase tracking-wider">Generated SQL</span>
                                            <button type="button" id="copy-btn-${item.id}" onclick="copySql(${item.id})" class="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-semibold text-[#005F85] hover:text-[#004D6B] hover:bg-white transition-colors">
                                                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                                                <span>Copy SQL</span>
                                            </button>
                                        </div>
                                        <pre class="p-4 text-xs sm:text-[13px] font-mono leading-relaxed text-clariva-heading overflow-x-auto"><code>${highlightSQL(item.sql)}</code></pre>
                                    </div>
                                ` : ''}
                            </div>
                        </article>
                    `;
                }).join('');

                return `
                    <section class="space-y-3">
                        <div class="flex items-center gap-2 px-1">
                            <h2 class="text-xs font-semibold uppercase tracking-wider text-slate-400">${groupName}</h2>
                            <span class="text-[11px] font-medium text-slate-400">(${items.length})</span>
                        </div>
                        <div class="space-y-3">
                            ${cards}
                        </div>
                    </section>
                `;
            }).join('');

            container.innerHTML = html;
        }

        // Toggle SQL block for an item
        function toggleSql(id) {
            if (expandedSqlIds.has(id)) {
                expandedSqlIds.delete(id);
            } else {
                expandedSqlIds.add(id);
            }
            renderHistory();
        }

        // Copy SQL using execCommand fallback (iframe safe)
        function copySql(id) {
            const item = historyItems.find(i => i.id === id);
            if (!item) return;
            const textarea = document.createElement('textarea');
            textarea.value = item.sql;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                const btn = document.getElementById(`copy-btn-${id}`);
                if (btn) {
                    btn.innerHTML = `<span class="text-emerald-600">Copied!</span>`;
                    setTimeout(() => renderHistory(), 1400);
                }
                showToast('SQL copied to clipboard');
            } catch (err) {
                showToast('Could not copy SQL');
            }
            document.body.removeChild(textarea);
        }

        // Star / Bookmark toggle
        function toggleStar(id) {
            const item = historyItems.find(i => i.id === id);
            if (!item) return;
            item.starred = !item.starred;
            renderHistory();
            showToast(item.starred ? 'Added to starred queries' : 'Removed from starred');
        }

        // Instant delete from history
        function deleteItem(id) {
            historyItems = historyItems.filter(i => i.id !== id);
            expandedSqlIds.delete(id);
            renderHistory();
            showToast('Removed from history');
        }

        // Re-run Preview Modal
        function openRerunModal(id) {
            const item = historyItems.find(i => i.id === id);
            if (!item) return;
            document.getElementById('rerunDbLabel').textContent = item.db;
            document.getElementById('rerunQuestion').textContent = item.question;
            document.getElementById('rerunSql').innerHTML = highlightSQL(item.sql);
            const modal = document.getElementById('rerunModal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
        }

        function closeRerunModal() {
            const modal = document.getElementById('rerunModal');
            modal.classList.add('hidden');
            modal.classList.remove('flex');
        }

        // Mobile Sidebar Drawer Toggle
        function toggleSidebar(open) {
            const sidebar = document.getElementById('sidebar');
            const backdrop = document.getElementById('sidebarBackdrop');
            if (open) {
                sidebar.classList.remove('-translate-x-full');
                backdrop.classList.remove('hidden');
            } else {
                sidebar.classList.add('-translate-x-full');
                backdrop.classList.add('hidden');
            }
        }

        // Sign Out Modal
        function openSignOutModal() {
            const modal = document.getElementById('signOutModal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
        }

        function closeSignOutModal() {
            const modal = document.getElementById('signOutModal');
            modal.classList.add('hidden');
            modal.classList.remove('flex');
        }

        function confirmSignOut() {
            closeSignOutModal();
            showToast('Signed out of Clariva workspace');
        }

        // Toast Helper
        let toastTimer;
        function showToast(msg) {
            const toast = document.getElementById('toast');
            document.getElementById('toastMessage').textContent = msg;
            toast.classList.remove('translate-y-12', 'opacity-0');
            clearTimeout(toastTimer);
            toastTimer = setTimeout(() => {
                toast.classList.add('translate-y-12', 'opacity-0');
            }, 2600);
        }

        // Initial render
        renderHistory();
    </script>
</body>
</html>