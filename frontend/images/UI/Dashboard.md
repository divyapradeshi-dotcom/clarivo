  dashborad should take my database do not geneter your own data
  <!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Dashboard — Clariva Text-to-SQL</title>
    <!-- Tailwind CSS via CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Chart.js via CDN -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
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
                            tint: '#E6F2F6',
                            sky: '#38BDF8',
                            heading: '#1E293B',
                            text: '#475569',
                            muted: '#64748B',
                            bg: '#F8FAFC',
                            border: '#E2E8F0',
                        }
                    }
                }
            }
        }
    </script>
    <style>
        /* Subtle custom scrollbar */
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: #F8FAFC; }
        ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 9999px; }
        ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }

        /* Smooth fade-up entrance */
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
            <a href="clariva_home.html" class="flex items-center gap-2.5 group focus:outline-none">
                <!-- Custom Clariva SVG Logo (Light blue chat bubble flowing into stacked database cylinder) -->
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
            <button type="button" onclick="toggleSidebar(false)" class="lg:hidden p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close sidebar">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
            </button>
        </div>

        <!-- Navigation Links -->
        <nav class="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
            <a href="clariva_home.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 12l2-2m0 0l7-7 7 7M5 10v10a1 1 0 001 1h3m10-11l2 2m-2-2v10a1 1 0 01-1 1h-3m-6 0a1 1 0 001-1v-4a1 1 0 011-1h2a1 1 0 011 1v4a1 1 0 001 1m-6 0h6"/></svg>
                <span>Home</span>
            </a>

            <!-- Active Dashboard Link -->
            <a href="clariva_dashboard.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold bg-[#E6F2F6] text-[#005F85] transition-colors">
                <svg class="w-5 h-5 shrink-0 text-[#005F85]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 5a1 1 0 011-1h4a1 1 0 011 1v5a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM14 5a1 1 0 011-1h4a1 1 0 011 1v2a1 1 0 01-1 1h-4a1 1 0 01-1-1V5zM4 15a1 1 0 011-1h4a1 1 0 011 1v4a1 1 0 01-1 1H5a1 1 0 01-1-1v-4zM14 12a1 1 0 011-1h4a1 1 0 011 1v7a1 1 0 01-1 1h-4a1 1 0 01-1-1v-7z"/></svg>
                <span>Dashboard</span>
            </a>

            <a href="clariva_ask.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
                <span>Ask</span>
            </a>

            <a href="clariva_history.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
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
                <img src="https://placehold.co/80x80/E6F2F6/005F85?text=AR" onerror="this.src='https://placehold.co/80x80/E6F2F6/005F85?text=AR'" alt="Alex Rivera" class="w-9 h-9 rounded-full object-cover ring-2 ring-[#005F85]/15 shrink-0">
                <div class="min-w-0 flex-1">
                    <p class="text-sm font-semibold text-clariva-heading truncate">Alex Rivera</p>
                    <p class="text-xs text-clariva-muted truncate">alex@clariva.io</p>
                </div>
                <button type="button" onclick="openSignOutModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors shrink-0" title="Sign Out" aria-label="Sign Out">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
                </button>
            </div>
        </div>
    </aside>

    <!-- Main Content Area -->
    <div class="flex-1 lg:pl-64 flex flex-col min-w-0 h-screen">

        <!-- Mobile-only Header Bar -->
        <header class="lg:hidden h-14 px-4 bg-white/95 backdrop-blur border-b border-clariva-border flex items-center justify-between shrink-0 z-20">
            <button type="button" onclick="toggleSidebar(true)" class="p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100" aria-label="Open menu">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"/></svg>
            </button>
            <span class="text-base font-bold text-clariva-heading tracking-tight">Clariva</span>
            <a href="clariva_profile.html" class="shrink-0">
                <img src="https://placehold.co/64x64/E6F2F6/005F85?text=AR" onerror="this.src='https://placehold.co/64x64/E6F2F6/005F85?text=AR'" alt="Alex Rivera" class="w-8 h-8 rounded-full object-cover ring-1 ring-[#005F85]/20">
            </a>
        </header>

        <!-- Scrollable Dashboard Workspace -->
        <main class="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-7 sm:py-9">
            <div class="max-w-6xl mx-auto w-full space-y-6 pb-8 animate-fade-up">

                <!-- 1. Header Row with Controls -->
                <div class="flex flex-col xl:flex-row xl:items-end justify-between gap-4">
                    <div>
                        <h1 class="text-2xl sm:text-3xl font-bold text-clariva-heading tracking-tight">Your Dashboard !!</h1>
                        <p class="text-sm sm:text-[15px] text-clariva-muted mt-1">See how your team is turning questions into answers in plain English.</p>
                    </div>

                    <!-- Right Controls: Date Range, Database Filter, Export CSV -->
                    <div class="flex flex-wrap items-center gap-2.5 shrink-0">
                        <!-- Date Range Dropdown -->
                        <div class="relative">
                            <select id="dateRangeFilter" onchange="updateDashboard()" aria-label="Select date range" class="appearance-none bg-white border border-clariva-border hover:border-slate-300 rounded-xl pl-3.5 pr-9 py-2.5 text-sm font-medium text-clariva-heading focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 cursor-pointer shadow-sm transition-all">
                                <option value="7d">Last 7 days</option>
                                <option value="30d" selected>Last 30 days</option>
                                <option value="qtr">This quarter</option>
                            </select>
                            <svg class="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>
                        </div>

                        <!-- Database Filter Dropdown -->
                        <div class="relative">
                            <select id="dbFilter" onchange="updateDashboard()" aria-label="Filter by database" class="appearance-none bg-white border border-clariva-border hover:border-slate-300 rounded-xl pl-3.5 pr-9 py-2.5 text-sm font-medium text-clariva-heading focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 cursor-pointer shadow-sm transition-all">
                                <option value="all">All databases</option>
                                <option value="production_db">production_db</option>
                                <option value="analytics_warehouse">analytics_warehouse</option>
                                <option value="sales_crm">sales_crm</option>
                            </select>
                            <svg class="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>
                        </div>

                        <!-- Export CSV Button -->
                        <button type="button" onclick="exportDashboardCSV()" class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#005F85] hover:bg-[#004D6B] text-white text-sm font-semibold shadow-sm transition-colors">
                            <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                            <span>Export CSV</span>
                        </button>
                    </div>
                </div>

                <!-- 2. KPI Stats Row (4 cards) -->
                <section class="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                    <!-- KPI 1: Questions Asked -->
                    <div class="bg-white rounded-2xl border border-clariva-border shadow-sm p-5 space-y-3">
                        <div class="flex items-center justify-between gap-2">
                            <div class="w-10 h-10 rounded-xl bg-[#E6F2F6] text-[#005F85] flex items-center justify-center shrink-0">
                                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
                            </div>
                            <span id="kpiQuestionsTrend" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">+14.2%</span>
                        </div>
                        <div>
                            <p id="kpiQuestions" class="text-2xl font-bold text-clariva-heading leading-tight tabular-nums">1,284</p>
                            <p class="text-xs font-medium text-clariva-muted mt-0.5">Questions Asked</p>
                        </div>
                    </div>

                    <!-- KPI 2: Avg. Response Time -->
                    <div class="bg-white rounded-2xl border border-clariva-border shadow-sm p-5 space-y-3">
                        <div class="flex items-center justify-between gap-2">
                            <div class="w-10 h-10 rounded-xl bg-[#E6F2F6] text-[#005F85] flex items-center justify-center shrink-0">
                                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M13 10V3L4 14h7v7l9-11h-7z"/></svg>
                            </div>
                            <span id="kpiSpeedTrend" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">-18%</span>
                        </div>
                        <div>
                            <p id="kpiSpeed" class="text-2xl font-bold text-clariva-heading leading-tight tabular-nums">1.2s</p>
                            <p class="text-xs font-medium text-clariva-muted mt-0.5">Avg. Response Time</p>
                        </div>
                    </div>

                    <!-- KPI 3: Query Success Rate -->
                    <div class="bg-white rounded-2xl border border-clariva-border shadow-sm p-5 space-y-3">
                        <div class="flex items-center justify-between gap-2">
                            <div class="w-10 h-10 rounded-xl bg-[#E6F2F6] text-[#005F85] flex items-center justify-center shrink-0">
                                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                            </div>
                            <span id="kpiSuccessTrend" class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">+1.1%</span>
                        </div>
                        <div>
                            <p id="kpiSuccess" class="text-2xl font-bold text-clariva-heading leading-tight tabular-nums">98.4%</p>
                            <p class="text-xs font-medium text-clariva-muted mt-0.5">Query Success Rate</p>
                        </div>
                    </div>

                    <!-- KPI 4: Active Databases -->
                    <div class="bg-white rounded-2xl border border-clariva-border shadow-sm p-5 space-y-3">
                        <div class="flex items-center justify-between gap-2">
                            <div class="w-10 h-10 rounded-xl bg-[#E6F2F6] text-[#005F85] flex items-center justify-center shrink-0">
                                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path stroke-linecap="round" stroke-linejoin="round" d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path stroke-linecap="round" stroke-linejoin="round" d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
                            </div>
                            <span class="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                                <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>Online
                            </span>
                        </div>
                        <div>
                            <p id="kpiDbs" class="text-2xl font-bold text-clariva-heading leading-tight tabular-nums">3 online</p>
                            <p id="kpiTables" class="text-xs font-medium text-clariva-muted mt-0.5">42 tables synced</p>
                        </div>
                    </div>
                </section>

                <!-- 3. Charts Row (2-column grid on desktop: 2/3 left, 1/3 right) -->
                <section class="grid grid-cols-1 lg:grid-cols-3 gap-5">
                    <!-- Left Chart: Questions Asked Over Time -->
                    <div class="lg:col-span-2 bg-white rounded-2xl border border-clariva-border shadow-sm p-5 sm:p-6 flex flex-col">
                        <div class="flex items-center justify-between gap-3 mb-4">
                            <div>
                                <h2 class="text-base font-semibold text-clariva-heading">Questions Asked Over Time</h2>
                                <p id="timeChartSubtitle" class="text-xs text-clariva-muted mt-0.5">Plain-English queries run over the last 30 days</p>
                            </div>
                        </div>
                        <div class="relative flex-1 min-h-[260px] w-full">
                            <canvas id="questionsOverTimeChart"></canvas>
                        </div>
                    </div>

                    <!-- Right Chart: Queries by Database -->
                    <div class="bg-white rounded-2xl border border-clariva-border shadow-sm p-5 sm:p-6 flex flex-col justify-between">
                        <div>
                            <h2 class="text-base font-semibold text-clariva-heading">Queries by Database</h2>
                            <p class="text-xs text-clariva-muted mt-0.5">Where your team asks the most questions</p>
                        </div>

                        <div class="relative h-48 w-full my-4 flex items-center justify-center">
                            <canvas id="queriesByDbChart"></canvas>
                        </div>

                        <!-- Clean Custom Legend -->
                        <div class="space-y-2.5 pt-3 border-t border-slate-100">
                            <div class="flex items-center justify-between text-xs">
                                <span class="flex items-center gap-2 font-mono font-medium text-clariva-heading">
                                    <span class="w-2.5 h-2.5 rounded-full bg-[#005F85] shrink-0"></span>production_db
                                </span>
                                <span id="legendProd" class="font-semibold text-clariva-heading tabular-nums">58%</span>
                            </div>
                            <div class="flex items-center justify-between text-xs">
                                <span class="flex items-center gap-2 font-mono font-medium text-clariva-heading">
                                    <span class="w-2.5 h-2.5 rounded-full bg-[#38BDF8] shrink-0"></span>analytics_warehouse
                                </span>
                                <span id="legendAnalytics" class="font-semibold text-clariva-heading tabular-nums">28%</span>
                            </div>
                            <div class="flex items-center justify-between text-xs">
                                <span class="flex items-center gap-2 font-mono font-medium text-clariva-heading">
                                    <span class="w-2.5 h-2.5 rounded-full bg-[#94A3B8] shrink-0"></span>sales_crm
                                </span>
                                <span id="legendSales" class="font-semibold text-clariva-heading tabular-nums">14%</span>
                            </div>
                        </div>
                    </div>
                </section>

                <!-- 4. Recent Queries Table Card -->
                <section class="bg-white rounded-2xl border border-clariva-border shadow-sm overflow-hidden">
                    <div class="px-5 sm:px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                        <div>
                            <h2 class="text-base font-semibold text-clariva-heading">Recent Queries</h2>
                            <p class="text-xs text-clariva-muted mt-0.5">Your latest plain-English questions and generated SQL.</p>
                        </div>
                        <a href="clariva_history.html" class="inline-flex items-center gap-1 text-xs font-semibold text-[#005F85] hover:text-[#004D6B] shrink-0 transition-colors">
                            <span>View all history</span>
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7"/></svg>
                        </a>
                    </div>

                    <div class="overflow-x-auto">
                        <table class="w-full border-collapse text-left">
                            <thead>
                                <tr class="bg-slate-50 border-b border-clariva-border text-[11px] font-semibold uppercase tracking-wider text-clariva-muted">
                                    <th class="px-5 sm:px-6 py-3 whitespace-nowrap">Question</th>
                                    <th class="px-4 py-3 whitespace-nowrap">Database</th>
                                    <th class="px-4 py-3 whitespace-nowrap">Run Time</th>
                                    <th class="px-4 py-3 whitespace-nowrap">Status</th>
                                    <th class="px-5 sm:px-6 py-3 text-right whitespace-nowrap">Action</th>
                                </tr>
                            </thead>
                            <tbody id="recentQueriesBody" class="divide-y divide-slate-100"></tbody>
                        </table>
                    </div>
                </section>

            </div>
        </main>
    </div>

    <!-- View SQL Modal -->
    <div id="sqlModal" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]">
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-lg w-full overflow-hidden animate-fade-up">
            <div class="px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                <div class="min-w-0">
                    <h3 class="text-base font-bold text-clariva-heading truncate">Generated SQL</h3>
                    <p id="sqlModalDb" class="text-xs font-mono text-clariva-muted mt-0.5">production_db</p>
                </div>
                <button type="button" onclick="closeSqlModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
            </div>
            <div class="p-6 space-y-4">
                <div>
                    <p class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">Question</p>
                    <p id="sqlModalQuestion" class="text-sm font-semibold text-clariva-heading"></p>
                </div>
                <div class="rounded-xl bg-slate-50 border border-slate-200 overflow-hidden">
                    <div class="flex items-center justify-between px-3.5 py-2 border-b border-slate-200 bg-slate-100/70">
                        <span class="text-[11px] font-mono font-semibold text-clariva-muted uppercase tracking-wider">SQL Query</span>
                        <button type="button" id="copySqlModalBtn" onclick="copyModalSql()" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-md text-xs font-semibold text-[#005F85] hover:text-[#004D6B] hover:bg-white transition-colors">
                            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                            <span>Copy SQL</span>
                        </button>
                    </div>
                    <pre id="sqlModalCode" class="p-4 text-xs sm:text-[13px] font-mono leading-relaxed text-clariva-heading overflow-x-auto"></pre>
                </div>
            </div>
            <div class="px-6 py-4 bg-slate-50/70 border-t border-slate-100 flex items-center justify-end gap-2.5">
                <button type="button" onclick="closeSqlModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">
                    Close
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
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-sm w-full p-6 space-y-5 animate-fade-up">
            <div class="flex items-start gap-3.5">
                <div class="w-10 h-10 rounded-full bg-rose-50 text-rose-600 border border-rose-100 flex items-center justify-center shrink-0">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
                </div>
                <div>
                    <h3 class="text-base font-bold text-clariva-heading">Ready to sign out?</h3>
                    <p class="text-sm text-clariva-muted mt-1">You can jump right back in anytime to ask questions and check your dashboard.</p>
                </div>
            </div>
            <div class="flex items-center justify-end gap-2.5">
                <button type="button" onclick="closeSignOutModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">
                    Cancel
                </button>
                <button type="button" onclick="confirmSignOut()" class="px-4 py-2 rounded-xl text-sm font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] shadow-sm transition-colors">
                    Confirm Sign Out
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
        // Sample Datasets per Date Range
        const DASHBOARD_DATA = {
            '7d': {
                subtitle: 'Plain-English queries run over the last 7 days',
                kpis: { questions: '312', qTrend: '+9.4%', speed: '1.1s', sTrend: '-12%', success: '98.9%', sucTrend: '+0.6%', dbs: '3 online', tables: '42 tables synced' },
                labels: ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
                series: [42, 58, 49, 64, 53, 21, 25],
                dbMix: [56, 30, 14]
            },
            '30d': {
                subtitle: 'Plain-English queries run over the last 30 days',
                kpis: { questions: '1,284', qTrend: '+14.2%', speed: '1.2s', sTrend: '-18%', success: '98.4%', sucTrend: '+1.1%', dbs: '3 online', tables: '42 tables synced' },
                labels: ['Week 1', 'Week 2', 'Week 3', 'Week 4'],
                series: [268, 314, 342, 360],
                dbMix: [58, 28, 14]
            },
            'qtr': {
                subtitle: 'Plain-English queries run this quarter',
                kpis: { questions: '3,940', qTrend: '+22.8%', speed: '1.3s', sTrend: '-21%', success: '98.1%', sucTrend: '+1.9%', dbs: '3 online', tables: '42 tables synced' },
                labels: ['Oct', 'Nov', 'Dec'],
                series: [1180, 1340, 1420],
                dbMix: [54, 31, 15]
            }
        };

        const DB_MULTIPLIERS = {
            all: 1,
            production_db: 0.58,
            analytics_warehouse: 0.28,
            sales_crm: 0.14
        };

        // 5 Realistic Recent Queries
        const RECENT_QUERIES = [
            {
                id: 1,
                question: 'Top 10 customers by revenue',
                db: 'production_db',
                runTime: '0.8s',
                status: 'Completed',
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
                question: 'Monthly signups this year',
                db: 'analytics_warehouse',
                runTime: '1.4s',
                status: 'Completed',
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
                question: 'Churn rate by subscription tier',
                db: 'analytics_warehouse',
                runTime: '1.1s',
                status: 'Completed',
                sql: `SELECT plan_tier,
       COUNT(*) FILTER (WHERE status = 'churned') AS churned_accounts,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'churned') / COUNT(*), 2) AS churn_rate_pct
FROM subscriptions
WHERE billing_quarter = '2026-Q4'
GROUP BY plan_tier
ORDER BY churn_rate_pct ASC;`
            },
            {
                id: 4,
                question: 'Average order value by region',
                db: 'production_db',
                runTime: '0.9s',
                status: 'Completed',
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
                id: 5,
                question: 'Active trials expiring this week',
                db: 'sales_crm',
                runTime: '0.7s',
                status: 'Completed',
                sql: `SELECT account_name,
       owner_name,
       trial_end_date,
       estimated_arr
FROM trials
WHERE status = 'active'
  AND trial_end_date BETWEEN CURRENT_DATE AND CURRENT_DATE + INTERVAL '7 days'
ORDER BY trial_end_date ASC;`
            }
        ];

        const DB_DOT_COLORS = {
            production_db: 'bg-[#005F85]',
            analytics_warehouse: 'bg-[#38BDF8]',
            sales_crm: 'bg-[#94A3B8]'
        };

        let timeChart = null;
        let dbChart = null;
        let activeModalSql = '';

        // Initialize Chart.js instances
        function initCharts() {
            const timeCtx = document.getElementById('questionsOverTimeChart').getContext('2d');
            timeChart = new Chart(timeCtx, {
                type: 'bar',
                data: {
                    labels: DASHBOARD_DATA['30d'].labels,
                    datasets: [{
                        label: 'Questions Asked',
                        data: DASHBOARD_DATA['30d'].series,
                        backgroundColor: '#005F85',
                        hoverBackgroundColor: '#004D6B',
                        borderRadius: 8,
                        borderSkipped: false,
                        maxBarThickness: 56
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            backgroundColor: '#1E293B',
                            titleFont: { family: 'Inter', size: 12, weight: '600' },
                            bodyFont: { family: 'Inter', size: 12 },
                            padding: 10,
                            cornerRadius: 8,
                            displayColors: false
                        }
                    },
                    scales: {
                        x: {
                            grid: { display: false },
                            border: { display: false },
                            ticks: { color: '#64748B', font: { family: 'Inter', size: 12 } }
                        },
                        y: {
                            beginAtZero: true,
                            border: { display: false },
                            grid: { color: '#F1F5F9' },
                            ticks: { color: '#64748B', font: { family: 'Inter', size: 12 }, precision: 0 }
                        }
                    }
                }
            });

            const dbCtx = document.getElementById('queriesByDbChart').getContext('2d');
            dbChart = new Chart(dbCtx, {
                type: 'doughnut',
                data: {
                    labels: ['production_db', 'analytics_warehouse', 'sales_crm'],
                    datasets: [{
                        data: DASHBOARD_DATA['30d'].dbMix,
                        backgroundColor: ['#005F85', '#38BDF8', '#94A3B8'],
                        borderWidth: 2,
                        borderColor: '#FFFFFF',
                        hoverOffset: 6
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    cutout: '68%',
                    plugins: {
                        legend: { display: false },
                        tooltip: {
                            backgroundColor: '#1E293B',
                            titleFont: { family: 'JetBrains Mono', size: 12 },
                            bodyFont: { family: 'Inter', size: 12 },
                            padding: 10,
                            cornerRadius: 8,
                            callbacks: {
                                label: (ctx) => ` ${ctx.parsed}% of queries`
                            }
                        }
                    }
                }
            });
        }

        // Update KPIs, charts, and Recent Queries table when filters change
        function updateDashboard() {
            const range = document.getElementById('dateRangeFilter').value;
            const db = document.getElementById('dbFilter').value;
            const data = DASHBOARD_DATA[range];
            const mult = DB_MULTIPLIERS[db] || 1;

            // Update KPIs
            const rawTotal = parseInt(data.kpis.questions.replace(/,/g, ''), 10);
            const scaledTotal = Math.round(rawTotal * mult);
            document.getElementById('kpiQuestions').textContent = scaledTotal.toLocaleString();
            document.getElementById('kpiQuestionsTrend').textContent = data.kpis.qTrend;
            document.getElementById('kpiSpeed').textContent = data.kpis.speed;
            document.getElementById('kpiSpeedTrend').textContent = data.kpis.sTrend;
            document.getElementById('kpiSuccess').textContent = data.kpis.success;
            document.getElementById('kpiSuccessTrend').textContent = data.kpis.sucTrend;
            document.getElementById('timeChartSubtitle').textContent = db === 'all'
                ? data.subtitle
                : `${data.subtitle} • filtered to ${db}`;

            // Update Time Series Chart
            timeChart.data.labels = data.labels;
            timeChart.data.datasets[0].data = data.series.map(v => Math.max(1, Math.round(v * mult)));
            timeChart.update();

            // Update Doughnut Chart & Legend
            dbChart.data.datasets[0].data = data.dbMix;
            dbChart.update();
            document.getElementById('legendProd').textContent = `${data.dbMix[0]}%`;
            document.getElementById('legendAnalytics').textContent = `${data.dbMix[1]}%`;
            document.getElementById('legendSales').textContent = `${data.dbMix[2]}%`;

            // Filter Recent Queries table
            renderRecentQueries(db);
        }

        function renderRecentQueries(dbFilter = 'all') {
            const tbody = document.getElementById('recentQueriesBody');
            const rows = dbFilter === 'all'
                ? RECENT_QUERIES
                : RECENT_QUERIES.filter(q => q.db === dbFilter);

            tbody.innerHTML = rows.map(item => `
                <tr class="hover:bg-slate-50/80 transition-colors">
                    <td class="px-5 sm:px-6 py-3.5 text-sm font-semibold text-clariva-heading whitespace-nowrap">${escapeHtml(item.question)}</td>
                    <td class="px-4 py-3.5 whitespace-nowrap">
                        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-50 border border-slate-200 font-mono text-[11px] font-medium text-clariva-heading">
                            <span class="w-1.5 h-1.5 rounded-full ${DB_DOT_COLORS[item.db] || 'bg-slate-400'}"></span>
                            ${escapeHtml(item.db)}
                        </span>
                    </td>
                    <td class="px-4 py-3.5 text-sm text-clariva-muted tabular-nums whitespace-nowrap">${escapeHtml(item.runTime)}</td>
                    <td class="px-4 py-3.5 whitespace-nowrap">
                        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                            ${escapeHtml(item.status)}
                        </span>
                    </td>
                    <td class="px-5 sm:px-6 py-3.5 text-right whitespace-nowrap">
                        <button type="button" onclick="openSqlModal(${item.id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-[#005F85] hover:text-white bg-[#E6F2F6] hover:bg-[#005F85] transition-colors">
                            <span>View SQL</span>
                        </button>
                    </td>
                </tr>
            `).join('');
        }

        // Export sample CSV report
        function exportDashboardCSV() {
            const range = document.getElementById('dateRangeFilter').value;
            const db = document.getElementById('dbFilter').value;
            const csvLines = [
                'Question,Database,Run Time,Status',
                ...RECENT_QUERIES
                    .filter(q => db === 'all' || q.db === db)
                    .map(q => `"${q.question}","${q.db}","${q.runTime}","${q.status}"`)
            ];
            const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `clariva-dashboard-${range}-${db}.csv`;
            a.click();
            URL.revokeObjectURL(url);
            showToast('Exported dashboard report to CSV');
        }

        // Light SQL Syntax Highlighter
        function highlightSQL(sql) {
            const keywords = /\b(SELECT|FROM|JOIN|ON|WHERE|GROUP BY|ORDER BY|LIMIT|AS|AND|OR|DESC|ASC|FILTER|BETWEEN|INTERVAL|DATE_TRUNC|CURRENT_DATE)\b/g;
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

        // SQL Preview Modal Controls
        function openSqlModal(id) {
            const item = RECENT_QUERIES.find(q => q.id === id);
            if (!item) return;
            activeModalSql = item.sql;
            document.getElementById('sqlModalDb').textContent = item.db;
            document.getElementById('sqlModalQuestion').textContent = item.question;
            document.getElementById('sqlModalCode').innerHTML = highlightSQL(item.sql);
            const modal = document.getElementById('sqlModal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
        }

        function closeSqlModal() {
            const modal = document.getElementById('sqlModal');
            modal.classList.add('hidden');
            modal.classList.remove('flex');
        }

        function copyModalSql() {
            if (!activeModalSql) return;
            const textarea = document.createElement('textarea');
            textarea.value = activeModalSql;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                const btn = document.getElementById('copySqlModalBtn');
                btn.innerHTML = `<span class="text-emerald-600">Copied!</span>`;
                setTimeout(() => {
                    btn.innerHTML = `
                        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                        <span>Copy SQL</span>
                    `;
                }, 1600);
                showToast('SQL copied to clipboard');
            } catch (err) {
                showToast('Could not copy SQL');
            }
            document.body.removeChild(textarea);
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

        // Sign Out Modal Controls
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
            showToast('You have been signed out.');
        }

        // Toast Helper
        let toastTimeout;
        function showToast(message) {
            const toast = document.getElementById('toast');
            document.getElementById('toastMessage').textContent = message;
            toast.classList.remove('translate-y-12', 'opacity-0');
            clearTimeout(toastTimeout);
            toastTimeout = setTimeout(() => {
                toast.classList.add('translate-y-12', 'opacity-0');
            }, 2600);
        }

        // Initialize on load
        window.onload = function () {
            initCharts();
            renderRecentQueries('all');
        };
    </script>
</body>
</html>