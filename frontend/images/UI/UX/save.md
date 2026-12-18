<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Saved Queries — Clariva Text-to-SQL</title>
    <!-- Tailwind CSS via CDN -->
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

            <a href="clariva_dashboard.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 5a1 1 0 011-1h4a1 1 0 011 1v5a1 1 0 01-1 1H5a1 1 0 01-1-1V5zM14 5a1 1 0 011-1h4a1 1 0 011 1v2a1 1 0 01-1 1h-4a1 1 0 01-1-1V5zM4 15a1 1 0 011-1h4a1 1 0 011 1v4a1 1 0 01-1 1H5a1 1 0 01-1-1v-4zM14 12a1 1 0 011-1h4a1 1 0 011 1v7a1 1 0 01-1 1h-4a1 1 0 01-1-1v-7z"/></svg>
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

            <!-- Active Saved Queries Link -->
            <a href="clariva_saved_queries.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold bg-[#E6F2F6] text-[#005F85] transition-colors">
                <svg class="w-5 h-5 shrink-0 text-[#005F85]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z"/></svg>
                <span>Saved Queries</span>
            </a>

            <div class="pt-3 mt-3 border-t border-slate-100">
                <p class="px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Account</p>
                <a href="clariva_profile.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                    <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
                    <span>Profile</span>
                </a>
            </div>
        </nav>

        <!-- Sidebar Bottom: Compact User Card with Sign Out Button -->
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

        <!-- Scrollable Saved Queries Workspace -->
        <main class="flex-1 overflow-y-auto px-4 sm:px-6 lg:px-8 py-7 sm:py-9">
            <div class="max-w-6xl mx-auto w-full space-y-6 pb-8 animate-fade-up">

                <!-- 1. Top Bar: Heading + "+ New Saved Query" -->
                <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
                    <div>
                        <h1 class="text-2xl sm:text-3xl font-bold text-clariva-heading tracking-tight">Saved Queries !!</h1>
                        <p class="text-sm sm:text-[15px] text-clariva-muted mt-1">Keep your favorite data questions handy and run them again in one click.</p>
                    </div>
                    <button type="button" onclick="openEditorModal()" class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#005F85] hover:bg-[#004D6B] text-white text-sm font-semibold shadow-sm transition-colors shrink-0">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4"/></svg>
                        <span>+ New Saved Query</span>
                    </button>
                </div>

                <!-- 2. Search, Database Dropdown & Tag Filter Chips -->
                <section class="bg-white rounded-2xl border border-clariva-border shadow-sm p-4 sm:p-5 space-y-3.5">
                    <div class="flex flex-col md:flex-row items-stretch md:items-center gap-3">
                        <!-- Search Bar -->
                        <div class="relative flex-1 min-w-0">
                            <svg class="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z"/></svg>
                            <input
                                id="searchInput"
                                type="text"
                                oninput="renderSavedQueries()"
                                placeholder="Search saved queries by title, question, or SQL..."
                                class="w-full pl-10 pr-4 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm text-clariva-heading placeholder-slate-400 focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 transition-all"
                            >
                        </div>

                        <!-- Database Filter Dropdown -->
                        <div class="relative shrink-0">
                            <select id="dbFilter" onchange="renderSavedQueries()" aria-label="Filter by database" class="w-full md:w-52 appearance-none pl-3.5 pr-9 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm font-medium text-clariva-heading focus:outline-none focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15 cursor-pointer transition-all">
                                <option value="all">All databases</option>
                                <option value="production_db">production_db</option>
                                <option value="analytics_warehouse">analytics_warehouse</option>
                                <option value="sales_crm">sales_crm</option>
                            </select>
                            <svg class="w-4 h-4 text-slate-400 absolute right-3 top-1/2 -translate-y-1/2 pointer-events-none" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>
                        </div>
                    </div>

                    <!-- Category / Tag Filter Chips -->
                    <div class="flex flex-wrap items-center justify-between gap-2 pt-1">
                        <div id="tagChips" class="flex flex-wrap items-center gap-2">
                            <button type="button" data-tag="All" onclick="selectTag('All')" class="tag-chip px-3 py-1.5 rounded-full text-xs font-semibold bg-[#005F85] text-white transition-colors">All</button>
                            <button type="button" data-tag="Revenue" onclick="selectTag('Revenue')" class="tag-chip px-3 py-1.5 rounded-full text-xs font-medium bg-clariva-bg text-clariva-text hover:bg-[#E6F2F6] hover:text-[#005F85] border border-clariva-border transition-colors">Revenue</button>
                            <button type="button" data-tag="Growth" onclick="selectTag('Growth')" class="tag-chip px-3 py-1.5 rounded-full text-xs font-medium bg-clariva-bg text-clariva-text hover:bg-[#E6F2F6] hover:text-[#005F85] border border-clariva-border transition-colors">Growth</button>
                            <button type="button" data-tag="Retention" onclick="selectTag('Retention')" class="tag-chip px-3 py-1.5 rounded-full text-xs font-medium bg-clariva-bg text-clariva-text hover:bg-[#E6F2F6] hover:text-[#005F85] border border-clariva-border transition-colors">Retention</button>
                            <button type="button" data-tag="Operations" onclick="selectTag('Operations')" class="tag-chip px-3 py-1.5 rounded-full text-xs font-medium bg-clariva-bg text-clariva-text hover:bg-[#E6F2F6] hover:text-[#005F85] border border-clariva-border transition-colors">Operations</button>
                        </div>
                        <button id="clearFiltersBtn" type="button" onclick="clearFilters()" class="hidden text-xs font-semibold text-[#005F85] hover:text-[#004D6B]">Reset filters</button>
                    </div>
                </section>

                <!-- 3. Responsive Grid of Saved Query Cards -->
                <section id="queriesGrid" class="grid grid-cols-1 md:grid-cols-2 gap-5"></section>

                <!-- 4. Empty State -->
                <section id="emptyState" class="hidden bg-white rounded-2xl border border-clariva-border shadow-sm p-10 sm:p-14 text-center animate-fade-up">
                    <div class="w-12 h-12 rounded-2xl bg-[#E6F2F6] text-[#005F85] flex items-center justify-center mx-auto mb-4">
                        <svg class="w-6 h-6" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z"/></svg>
                    </div>
                    <h2 class="text-lg font-bold text-clariva-heading">No saved queries match</h2>
                    <p class="text-sm text-clariva-muted mt-1 max-w-sm mx-auto">Try clearing your search or filters, or save a new query to keep it handy.</p>
                    <div class="flex flex-wrap items-center justify-center gap-2.5 mt-5">
                        <button type="button" onclick="clearFilters()" class="px-4 py-2 rounded-xl text-sm font-semibold text-[#005F85] bg-[#E6F2F6] hover:bg-[#d4e9f0] transition-colors">Clear filters</button>
                        <button type="button" onclick="openEditorModal()" class="px-4 py-2 rounded-xl text-sm font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] transition-colors">+ New Saved Query</button>
                    </div>
                </section>

            </div>
        </main>
    </div>

    <!-- Create / Edit Saved Query Modal -->
    <div id="editorModal" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]">
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-lg w-full overflow-hidden animate-fade-up">
            <div class="px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                <h3 id="editorModalTitle" class="text-base font-bold text-clariva-heading">New Saved Query</h3>
                <button type="button" onclick="closeEditorModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close modal">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
            </div>
            <form id="editorForm" onsubmit="saveQuery(event)" class="p-6 space-y-4">
                <input type="hidden" id="editQueryId">

                <div>
                    <label for="queryTitle" class="block text-xs font-semibold text-clariva-heading mb-1.5">Title</label>
                    <input id="queryTitle" type="text" required placeholder="e.g., Top Customers This Quarter" class="w-full px-3.5 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm text-clariva-heading focus:outline-none focus:bg-white focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15">
                </div>

                <div>
                    <label for="queryQuestion" class="block text-xs font-semibold text-clariva-heading mb-1.5">Plain-English Question</label>
                    <input id="queryQuestion" type="text" required placeholder="e.g., Show the top 10 customers by completed order revenue." class="w-full px-3.5 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm text-clariva-heading focus:outline-none focus:bg-white focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15">
                </div>

                <div class="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                    <div>
                        <label for="queryDb" class="block text-xs font-semibold text-clariva-heading mb-1.5">Database</label>
                        <select id="queryDb" class="w-full px-3.5 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm font-mono text-clariva-heading focus:outline-none focus:bg-white focus:border-[#005F85]">
                            <option value="production_db">production_db</option>
                            <option value="analytics_warehouse">analytics_warehouse</option>
                            <option value="sales_crm">sales_crm</option>
                        </select>
                    </div>
                    <div>
                        <label for="queryTag" class="block text-xs font-semibold text-clariva-heading mb-1.5">Tag / Folder</label>
                        <select id="queryTag" class="w-full px-3.5 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-sm text-clariva-heading focus:outline-none focus:bg-white focus:border-[#005F85]">
                            <option value="Revenue">Revenue</option>
                            <option value="Growth">Growth</option>
                            <option value="Retention">Retention</option>
                            <option value="Operations">Operations</option>
                        </select>
                    </div>
                </div>

                <div>
                    <label for="querySql" class="block text-xs font-semibold text-clariva-heading mb-1.5">SQL Query</label>
                    <textarea id="querySql" rows="4" required placeholder="SELECT * FROM customers LIMIT 10;" class="w-full px-3.5 py-2.5 rounded-xl bg-clariva-bg border border-clariva-border text-xs font-mono leading-relaxed text-clariva-heading focus:outline-none focus:bg-white focus:border-[#005F85] focus:ring-2 focus:ring-[#005F85]/15"></textarea>
                </div>

                <div class="flex items-center justify-end gap-2.5 pt-2">
                    <button type="button" onclick="closeEditorModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">Cancel</button>
                    <button type="submit" class="px-4 py-2 rounded-xl text-sm font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] shadow-sm transition-colors">Save Query</button>
                </div>
            </form>
        </div>
    </div>

    <!-- Run Now Results Modal -->
    <div id="runModal" class="fixed inset-0 z-50 hidden items-center justify-center p-4 bg-slate-900/40 backdrop-blur-[1px]">
        <div class="bg-white rounded-2xl border border-clariva-border shadow-xl max-w-2xl w-full overflow-hidden animate-fade-up">
            <div class="px-6 py-4 border-b border-slate-100 flex items-center justify-between gap-3">
                <div class="min-w-0">
                    <h3 id="runModalTitle" class="text-base font-bold text-clariva-heading truncate">Query Results</h3>
                    <p id="runModalMeta" class="text-xs font-mono text-clariva-muted mt-0.5">production_db • 0.8s</p>
                </div>
                <button type="button" onclick="closeRunModal()" class="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100" aria-label="Close results">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg>
                </button>
            </div>
            <div class="p-6 space-y-4">
                <p id="runModalQuestion" class="text-sm text-clariva-text"></p>
                <div class="rounded-xl border border-clariva-border overflow-x-auto">
                    <table class="w-full border-collapse text-left">
                        <thead id="runTableHead" class="bg-slate-50 border-b border-clariva-border text-[11px] font-semibold uppercase tracking-wider text-clariva-muted"></thead>
                        <tbody id="runTableBody" class="divide-y divide-slate-100 text-sm"></tbody>
                    </table>
                </div>
            </div>
            <div class="px-6 py-4 bg-slate-50/70 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2.5">
                <a href="clariva_ask.html" class="text-xs font-semibold text-[#005F85] hover:text-[#004D6B]">Open in Ask workspace →</a>
                <div class="flex items-center gap-2">
                    <button type="button" onclick="exportRunCSV()" class="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-clariva-heading bg-white hover:bg-slate-100 border border-slate-200 transition-colors">
                        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                        <span>Export CSV</span>
                    </button>
                    <button type="button" onclick="closeRunModal()" class="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] transition-colors">Done</button>
                </div>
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
                    <p class="text-sm text-clariva-muted mt-1">You can jump right back in anytime to ask questions and check your saved queries.</p>
                </div>
            </div>
            <div class="flex items-center justify-end gap-2.5">
                <button type="button" onclick="closeSignOutModal()" class="px-4 py-2 rounded-xl text-sm font-medium text-clariva-text hover:bg-slate-100 border border-slate-200 transition-colors">Cancel</button>
                <button type="button" onclick="confirmSignOut()" class="px-4 py-2 rounded-xl text-sm font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] shadow-sm transition-colors">Confirm Sign Out</button>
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
        let savedQueries = [
            {
                id: 1,
                title: 'Top Customers by Revenue',
                question: 'Who are our top 5 customers by completed revenue this year?',
                db: 'production_db',
                tag: 'Revenue',
                lastRun: '2 hours ago',
                pinned: true,
                sql: `SELECT c.company_name,
       ROUND(SUM(o.total_amount), 2) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'completed'
GROUP BY c.company_name
ORDER BY revenue DESC
LIMIT 5;`,
                sample: {
                    columns: ['Customer', 'Orders', 'Revenue'],
                    rows: [
                        ['Acme Corp', '48', '$94,200'],
                        ['Globex Systems', '36', '$78,500'],
                        ['Northwind Labs', '29', '$66,400'],
                        ['Initech Cloud', '24', '$61,800']
                    ]
                }
            },
            {
                id: 2,
                title: 'Monthly Signups & Pro Conversion',
                question: 'How many new users signed up each month and upgraded to Pro?',
                db: 'analytics_warehouse',
                tag: 'Growth',
                lastRun: 'Yesterday',
                pinned: true,
                sql: `SELECT TO_CHAR(created_at, 'Mon YYYY') AS month,
       COUNT(*) AS signups,
       COUNT(*) FILTER (WHERE plan = 'pro') AS pro_users
FROM users
GROUP BY month, DATE_TRUNC('month', created_at)
ORDER BY DATE_TRUNC('month', created_at) DESC
LIMIT 4;`,
                sample: {
                    columns: ['Month', 'Signups', 'Pro Users'],
                    rows: [
                        ['Dec 2026', '3,140', '635'],
                        ['Nov 2026', '2,820', '540'],
                        ['Oct 2026', '2,590', '480'],
                        ['Sep 2026', '2,410', '430']
                    ]
                }
            },
            {
                id: 3,
                title: 'Quarterly Churn by Plan Tier',
                question: 'Which subscription tier had the lowest churn rate last quarter?',
                db: 'analytics_warehouse',
                tag: 'Retention',
                lastRun: '3 days ago',
                pinned: false,
                sql: `SELECT plan_tier,
       ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'churned') / COUNT(*), 2) AS churn_pct
FROM subscriptions
GROUP BY plan_tier
ORDER BY churn_pct ASC;`,
                sample: {
                    columns: ['Plan Tier', 'Active', 'Churn Rate'],
                    rows: [
                        ['Enterprise', '340', '0.9%'],
                        ['Pro', '1,820', '2.1%'],
                        ['Starter', '2,410', '3.9%']
                    ]
                }
            },
            {
                id: 4,
                title: 'Failed Payments Last 7 Days',
                question: 'List recent failed card payments that need customer follow-up.',
                db: 'production_db',
                tag: 'Operations',
                lastRun: '5 days ago',
                pinned: false,
                sql: `SELECT invoice_id,
       customer_email,
       amount,
       failure_reason
FROM invoices
WHERE status = 'failed'
  AND created_at >= CURRENT_DATE - INTERVAL '7 days'
ORDER BY created_at DESC;`,
                sample: {
                    columns: ['Invoice', 'Amount', 'Reason'],
                    rows: [
                        ['INV-9041', '$1,250', 'Card expired'],
                        ['INV-9038', '$490', 'Insufficient funds'],
                        ['INV-9029', '$2,100', 'Issuer declined']
                    ]
                }
            },
            {
                id: 5,
                title: 'Enterprise Pipeline by Owner',
                question: 'What is the total open deal value per account executive in CRM?',
                db: 'sales_crm',
                tag: 'Revenue',
                lastRun: 'Dec 10',
                pinned: false,
                sql: `SELECT owner_name,
       COUNT(*) AS open_deals,
       ROUND(SUM(deal_value), 2) AS pipeline_value
FROM opportunities
WHERE stage NOT IN ('Closed Won', 'Closed Lost')
GROUP BY owner_name
ORDER BY pipeline_value DESC;`,
                sample: {
                    columns: ['Owner', 'Open Deals', 'Pipeline'],
                    rows: [
                        ['Maya Patel', '9', '$312,000'],
                        ['Liam Chen', '7', '$248,500'],
                        ['Sofia Ruiz', '6', '$194,000']
                    ]
                }
            },
            {
                id: 6,
                title: 'Trials Expiring This Week',
                question: 'Which active trials end in the next 7 days?',
                db: 'sales_crm',
                tag: 'Growth',
                lastRun: 'Dec 8',
                pinned: false,
                sql: `SELECT account_name,
       trial_end_date,
       estimated_arr
FROM trials
WHERE status = 'active'
  AND trial_end_date <= CURRENT_DATE + INTERVAL '7 days';`,
                sample: {
                    columns: ['Account', 'Ends In', 'Est. ARR'],
                    rows: [
                        ['Helios IO', '2 days', '$24,000'],
                        ['Kestrel Pay', '4 days', '$18,500'],
                        ['Solstice Labs', '6 days', '$32,000']
                    ]
                }
            }
        ];

        let activeTag = 'All';
        const expandedSqlIds = new Set();
        let activeRunQuery = null;

        const DB_DOT_COLORS = {
            production_db: 'bg-emerald-500',
            analytics_warehouse: 'bg-sky-500',
            sales_crm: 'bg-indigo-500'
        };

        const TAG_BADGE_STYLES = {
            Revenue: 'bg-[#E6F2F6] text-[#005F85] border-[#005F85]/20',
            Growth: 'bg-emerald-50 text-emerald-700 border-emerald-200',
            Retention: 'bg-amber-50 text-amber-700 border-amber-200',
            Operations: 'bg-slate-100 text-slate-700 border-slate-200'
        };

        function highlightSQL(sql) {
            const keywords = /\b(SELECT|FROM|JOIN|ON|WHERE|GROUP BY|ORDER BY|LIMIT|AS|AND|OR|DESC|ASC|FILTER|NOT|IN|INTERVAL|DATE_TRUNC|CURRENT_DATE)\b/g;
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

        function selectTag(tag) {
            activeTag = tag;
            document.querySelectorAll('.tag-chip').forEach(btn => {
                const isActive = btn.dataset.tag === tag;
                btn.className = isActive
                    ? 'tag-chip px-3 py-1.5 rounded-full text-xs font-semibold bg-[#005F85] text-white transition-colors'
                    : 'tag-chip px-3 py-1.5 rounded-full text-xs font-medium bg-clariva-bg text-clariva-text hover:bg-[#E6F2F6] hover:text-[#005F85] border border-clariva-border transition-colors';
            });
            renderSavedQueries();
        }

        function clearFilters() {
            document.getElementById('searchInput').value = '';
            document.getElementById('dbFilter').value = 'all';
            selectTag('All');
        }

        function renderSavedQueries() {
            const query = document.getElementById('searchInput').value.trim().toLowerCase();
            const db = document.getElementById('dbFilter').value;
            const grid = document.getElementById('queriesGrid');
            const emptyState = document.getElementById('emptyState');
            const clearBtn = document.getElementById('clearFiltersBtn');

            const hasFilter = query !== '' || db !== 'all' || activeTag !== 'All';
            clearBtn.classList.toggle('hidden', !hasFilter);

            const filtered = savedQueries
                .filter(item => {
                    const matchesQuery = !query
                        || item.title.toLowerCase().includes(query)
                        || item.question.toLowerCase().includes(query)
                        || item.sql.toLowerCase().includes(query);
                    const matchesDb = db === 'all' || item.db === db;
                    const matchesTag = activeTag === 'All' || item.tag === activeTag;
                    return matchesQuery && matchesDb && matchesTag;
                })
                .sort((a, b) => Number(b.pinned) - Number(a.pinned) || a.id - b.id);

            if (filtered.length === 0) {
                grid.innerHTML = '';
                emptyState.classList.remove('hidden');
                return;
            }

            emptyState.classList.add('hidden');

            grid.innerHTML = filtered.map(item => {
                const isExpanded = expandedSqlIds.has(item.id);
                const dotColor = DB_DOT_COLORS[item.db] || 'bg-slate-400';
                const tagStyle = TAG_BADGE_STYLES[item.tag] || 'bg-slate-100 text-slate-700 border-slate-200';

                return `
                    <article class="bg-white rounded-2xl border border-clariva-border shadow-sm hover:border-[#005F85]/35 transition-all p-5 flex flex-col justify-between gap-4 animate-fade-up">
                        <div class="space-y-3">
                            <!-- Top Row: Title + Pin Star -->
                            <div class="flex items-start justify-between gap-2">
                                <div class="min-w-0">
                                    <h3 class="text-base font-bold text-clariva-heading truncate">${escapeHtml(item.title)}</h3>
                                    <div class="flex flex-wrap items-center gap-2 mt-1.5">
                                        <span class="inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-full bg-slate-50 border border-slate-200 font-mono text-[11px] font-medium text-clariva-heading">
                                            <span class="w-1.5 h-1.5 rounded-full ${dotColor}"></span>
                                            ${escapeHtml(item.db)}
                                        </span>
                                        <span class="inline-flex items-center px-2.5 py-0.5 rounded-full border text-[11px] font-semibold ${tagStyle}">
                                            ${escapeHtml(item.tag)}
                                        </span>
                                    </div>
                                </div>
                                <button type="button" onclick="togglePin(${item.id})" class="p-1.5 rounded-xl border transition-colors shrink-0 ${item.pinned ? 'text-amber-500 bg-amber-50 border-amber-200' : 'text-slate-400 hover:text-amber-500 hover:bg-amber-50 border-transparent hover:border-amber-200'}" title="${item.pinned ? 'Unpin query' : 'Pin query'}" aria-label="Pin query">
                                    <svg class="w-4 h-4" fill="${item.pinned ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11.049 2.927c.3-.921 1.603-.921 1.902 0l1.519 4.674a1 1 0 00.95.69h4.915c.969 0 1.371 1.24.588 1.81l-3.976 2.888a1 1 0 00-.363 1.118l1.518 4.674c.3.922-.755 1.688-1.538 1.118l-3.976-2.888a1 1 0 00-1.176 0l-3.976 2.888c-.783.57-1.838-.197-1.538-1.118l1.518-4.674a1 1 0 00-.363-1.118l-3.976-2.888c-.784-.57-.38-1.81.588-1.81h4.914a1 1 0 00.951-.69l1.519-4.674z"/></svg>
                                </button>
                            </div>

                            <!-- Plain-English Question -->
                            <p class="text-sm text-clariva-text leading-relaxed">${escapeHtml(item.question)}</p>

                            <!-- Expandable SQL Preview -->
                            ${isExpanded ? `
                                <div class="rounded-xl bg-slate-50 border border-slate-200 overflow-hidden">
                                    <div class="flex items-center justify-between px-3 py-1.5 border-b border-slate-200 bg-slate-100/70">
                                        <span class="text-[10px] font-mono font-semibold text-clariva-muted uppercase tracking-wider">SQL</span>
                                        <button type="button" onclick="copySql(${item.id})" class="text-[11px] font-semibold text-[#005F85] hover:text-[#004D6B]">Copy SQL</button>
                                    </div>
                                    <pre class="p-3 text-xs font-mono leading-relaxed text-clariva-heading overflow-x-auto"><code>${highlightSQL(item.sql)}</code></pre>
                                </div>
                            ` : ''}
                        </div>

                        <!-- Card Footer: Last Run + Actions -->
                        <div class="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                            <span class="text-xs text-clariva-muted">Last run ${escapeHtml(item.lastRun)}</span>

                            <div class="flex items-center gap-1.5">
                                <button type="button" onclick="toggleSql(${item.id})" class="px-2.5 py-1.5 rounded-lg text-xs font-semibold text-clariva-muted hover:text-[#005F85] hover:bg-[#E6F2F6]/60 transition-colors">
                                    ${isExpanded ? 'Hide SQL' : 'View SQL'}
                                </button>
                                <button type="button" onclick="openEditorModal(${item.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-clariva-heading hover:bg-slate-100 transition-colors" title="Edit query" aria-label="Edit query">
                                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z"/></svg>
                                </button>
                                <button type="button" onclick="deleteQuery(${item.id})" class="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 transition-colors" title="Delete query" aria-label="Delete query">
                                    <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16"/></svg>
                                </button>
                                <button type="button" onclick="runQuery(${item.id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-white bg-[#005F85] hover:bg-[#004D6B] shadow-sm transition-colors">
                                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z"/><path stroke-linecap="round" stroke-linejoin="round" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                                    <span>Run Now</span>
                                </button>
                            </div>
                        </div>
                    </article>
                `;
            }).join('');
        }

        function togglePin(id) {
            const item = savedQueries.find(q => q.id === id);
            if (!item) return;
            item.pinned = !item.pinned;
            renderSavedQueries();
            showToast(item.pinned ? 'Pinned to top' : 'Unpinned query');
        }

        function toggleSql(id) {
            if (expandedSqlIds.has(id)) expandedSqlIds.delete(id);
            else expandedSqlIds.add(id);
            renderSavedQueries();
        }

        function copySql(id) {
            const item = savedQueries.find(q => q.id === id);
            if (!item) return;
            const textarea = document.createElement('textarea');
            textarea.value = item.sql;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                showToast('SQL copied to clipboard');
            } catch (err) {
                showToast('Could not copy SQL');
            }
            document.body.removeChild(textarea);
        }

        function deleteQuery(id) {
            savedQueries = savedQueries.filter(q => q.id !== id);
            expandedSqlIds.delete(id);
            renderSavedQueries();
            showToast('Deleted saved query');
        }

        // Editor Modal (Create & Edit)
        function openEditorModal(id = null) {
            const modal = document.getElementById('editorModal');
            const titleEl = document.getElementById('editorModalTitle');
            if (id) {
                const item = savedQueries.find(q => q.id === id);
                if (!item) return;
                titleEl.textContent = 'Edit Saved Query';
                document.getElementById('editQueryId').value = item.id;
                document.getElementById('queryTitle').value = item.title;
                document.getElementById('queryQuestion').value = item.question;
                document.getElementById('queryDb').value = item.db;
                document.getElementById('queryTag').value = item.tag;
                document.getElementById('querySql').value = item.sql;
            } else {
                titleEl.textContent = 'New Saved Query';
                document.getElementById('editorForm').reset();
                document.getElementById('editQueryId').value = '';
            }
            modal.classList.remove('hidden');
            modal.classList.add('flex');
        }

        function closeEditorModal() {
            const modal = document.getElementById('editorModal');
            modal.classList.add('hidden');
            modal.classList.remove('flex');
        }

        function saveQuery(e) {
            e.preventDefault();
            const idVal = document.getElementById('editQueryId').value;
            const title = document.getElementById('queryTitle').value.trim();
            const question = document.getElementById('queryQuestion').value.trim();
            const db = document.getElementById('queryDb').value;
            const tag = document.getElementById('queryTag').value;
            const sql = document.getElementById('querySql').value.trim();

            if (idVal) {
                const item = savedQueries.find(q => q.id === Number(idVal));
                if (item) {
                    item.title = title;
                    item.question = question;
                    item.db = db;
                    item.tag = tag;
                    item.sql = sql;
                }
                showToast('Saved query updated');
            } else {
                const nextId = Math.max(0, ...savedQueries.map(q => q.id)) + 1;
                savedQueries.unshift({
                    id: nextId,
                    title,
                    question,
                    db,
                    tag,
                    lastRun: 'Just now',
                    pinned: false,
                    sql,
                    sample: {
                        columns: ['Result', 'Count', 'Status'],
                        rows: [
                            ['Row A', '128', 'Synced'],
                            ['Row B', '94', 'Synced'],
                            ['Row C', '61', 'Synced']
                        ]
                    }
                });
                showToast('Saved new query');
            }
            closeEditorModal();
            renderSavedQueries();
        }

        // Run Now Results Modal
        function runQuery(id) {
            const item = savedQueries.find(q => q.id === id);
            if (!item) return;
            item.lastRun = 'Just now';
            activeRunQuery = item;

            document.getElementById('runModalTitle').textContent = item.title;
            document.getElementById('runModalMeta').textContent = `${item.db} • 0.9s`;
            document.getElementById('runModalQuestion').textContent = item.question;

            const sample = item.sample || {
                columns: ['Metric', 'Value'],
                rows: [['Total', '1,284']]
            };

            document.getElementById('runTableHead').innerHTML = `<tr>${
                sample.columns.map(c => `<th class="px-4 py-2.5 whitespace-nowrap">${escapeHtml(c)}</th>`).join('')
            }</tr>`;

            document.getElementById('runTableBody').innerHTML = sample.rows.map(r => `
                <tr class="hover:bg-slate-50">
                    ${r.map((cell, i) => `<td class="px-4 py-2.5 whitespace-nowrap ${i === 0 ? 'font-semibold text-clariva-heading' : 'text-clariva-text'}">${escapeHtml(cell)}</td>`).join('')}
                </tr>
            `).join('');

            const modal = document.getElementById('runModal');
            modal.classList.remove('hidden');
            modal.classList.add('flex');
            renderSavedQueries();
        }

        function closeRunModal() {
            const modal = document.getElementById('runModal');
            modal.classList.add('hidden');
            modal.classList.remove('flex');
        }

        function exportRunCSV() {
            if (!activeRunQuery || !activeRunQuery.sample) return;
            const { columns, rows } = activeRunQuery.sample;
            const csv = [
                columns.join(','),
                ...rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(','))
            ].join('\n');
            const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `${activeRunQuery.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.csv`;
            a.click();
            URL.revokeObjectURL(url);
            showToast('Exported results to CSV');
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

        // Initial render
        renderSavedQueries();
    </script>
</body>
</html>