1.refer @ask1.png and @ask2.png file for ui 

this code refernce <!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Ask — Clariva Text-to-SQL</title>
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
                            blue: '#005F85',
                            dark: '#004D6B',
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

        /* Smooth fade-up animation for new chat cards */
        @keyframes fadeUp {
            from { opacity: 0; transform: translateY(10px); }
            to { opacity: 1; transform: translateY(0); }
        }
        .animate-fade-up {
            animation: fadeUp 0.28s ease-out forwards;
        }

        /* Animated pulse dot for loading state */
        @keyframes pulseRing {
            0%, 100% { transform: scale(1); opacity: 1; }
            50% { transform: scale(1.25); opacity: 0.6; }
        }
        .animate-pulse-dot {
            animation: pulseRing 1.2s ease-in-out infinite;
        }

        /* SQL Syntax Highlighting Colors */
        .sql-kw { color: #005F85; font-weight: 500; }
        .sql-fn { color: #7c3aed; }
        .sql-str { color: #059669; }
        .sql-num { color: #d97706; }
        .sql-cm { color: #94a3b8; font-style: italic; }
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
            <!-- Active Ask Link -->
            <a href="clariva_ask.html" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold bg-[#005F85]/10 text-[#005F85] border border-[#005F85]/20 transition-colors">
                <svg class="w-5 h-5 shrink-0 text-[#005F85]" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/></svg>
                <span>Ask</span>
            </a>

            <a href="#" onclick="showToast('History panel coming soon'); return false;" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
                <span>History</span>
            </a>

            <a href="#" onclick="showToast('Saved Queries view coming soon'); return false;" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z"/></svg>
                <span>Saved Queries</span>
            </a>

            <a href="#" onclick="showToast('Data Sources manager coming soon'); return false;" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path stroke-linecap="round" stroke-linejoin="round" d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path stroke-linecap="round" stroke-linejoin="round" d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
                <span>Data Sources</span>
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

        <!-- Top Bar inside Main Area -->
        <header class="h-16 px-4 sm:px-6 bg-white/95 backdrop-blur border-b border-clariva-border flex items-center justify-between gap-4 shrink-0 z-20">
            <div class="flex items-center gap-3 min-w-0">
                <!-- Mobile Hamburger -->
                <button onclick="toggleSidebar(true)" class="lg:hidden p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100" aria-label="Open menu">
                    <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"/></svg>
                </button>
                <div class="min-w-0">
                    <h1 class="text-base sm:text-lg font-bold text-clariva-heading tracking-tight truncate">Ask your data</h1>
                </div>
            </div>

            <div class="flex items-center gap-2.5 shrink-0">
                <!-- Database Selector Dropdown Pill -->
                <div class="relative">
                    <button id="dbSelectorBtn" type="button" onclick="toggleDbMenu(event)" class="inline-flex items-center gap-2 px-3.5 py-2 rounded-full bg-slate-50 hover:bg-slate-100 border border-clariva-border text-xs sm:text-sm font-medium text-clariva-heading transition-colors focus:outline-none focus:ring-2 focus:ring-sky-200">
                        <span class="w-2 h-2 rounded-full bg-emerald-500 shrink-0"></span>
                        <span id="activeDbLabel" class="font-mono text-xs sm:text-[13px]">production_db</span>
                        <svg class="w-3.5 h-3.5 text-slate-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M19 9l-7 7-7-7"/></svg>
                    </button>

                    <!-- Dropdown Menu -->
                    <div id="dbDropdownMenu" class="hidden absolute right-0 mt-2 w-56 rounded-2xl bg-white border border-clariva-border shadow-lg py-1.5 z-30">
                        <p class="px-3.5 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Select Database</p>
                        <button type="button" onclick="selectDatabase('production_db', 'PostgreSQL • 24 tables')" class="w-full px-3.5 py-2 text-left hover:bg-sky-50 flex items-center justify-between gap-2 transition-colors">
                            <div>
                                <p class="text-xs font-mono font-semibold text-clariva-heading flex items-center gap-1.5">
                                    <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>production_db
                                </p>
                                <p class="text-[11px] text-clariva-muted pl-3">PostgreSQL • 24 tables</p>
                            </div>
                        </button>
                        <button type="button" onclick="selectDatabase('analytics_warehouse', 'BigQuery • 42 tables')" class="w-full px-3.5 py-2 text-left hover:bg-sky-50 flex items-center justify-between gap-2 transition-colors">
                            <div>
                                <p class="text-xs font-mono font-semibold text-clariva-heading flex items-center gap-1.5">
                                    <span class="w-1.5 h-1.5 rounded-full bg-sky-500"></span>analytics_warehouse
                                </p>
                                <p class="text-[11px] text-clariva-muted pl-3">BigQuery • 42 tables</p>
                            </div>
                        </button>
                        <button type="button" onclick="selectDatabase('sales_crm', 'Snowflake • 18 tables')" class="w-full px-3.5 py-2 text-left hover:bg-sky-50 flex items-center justify-between gap-2 transition-colors">
                            <div>
                                <p class="text-xs font-mono font-semibold text-clariva-heading flex items-center gap-1.5">
                                    <span class="w-1.5 h-1.5 rounded-full bg-indigo-500"></span>sales_crm
                                </p>
                                <p class="text-[11px] text-clariva-muted pl-3">Snowflake • 18 tables</p>
                            </div>
                        </button>
                    </div>
                </div>

                <!-- New Chat / Reset Button (visible once conversation starts) -->
                <button id="clearChatBtn" type="button" onclick="resetConversation()" class="hidden inline-flex items-center gap-1.5 px-3 py-2 rounded-full text-xs font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-100 border border-transparent hover:border-slate-200 transition-colors" title="New question">
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M12 4v16m8-8H4"/></svg>
                    <span class="hidden sm:inline">New</span>
                </button>
            </div>
        </header>

        <!-- Scrollable Chat / Results Area -->
        <main id="chatScrollArea" class="flex-1 overflow-y-auto px-4 sm:px-6 py-6 sm:py-8">
            <div class="max-w-4xl mx-auto w-full flex flex-col">

                <!-- Empty State (Centered Greeting + Starter Chips) -->
                <section id="emptyState" class="py-10 sm:py-16 flex flex-col items-center text-center animate-fade-up">
                    <!-- Subtle Icon Badge -->
                    <div class="w-14 h-14 rounded-2xl bg-[#005F85]/10 border border-[#005F85]/20 flex items-center justify-center mb-5 shadow-sm">
                        <svg class="w-7 h-7 text-[#005F85]" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                            <path stroke-linecap="round" stroke-linejoin="round" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z"/>
                        </svg>
                    </div>
                    <h2 class="text-2xl sm:text-3xl font-bold text-clariva-heading tracking-tight">
                        Welcome to Clariva !!
                    </h2>
                    <p class="text-sm sm:text-base text-clariva-text mt-2 max-w-lg">
                        An analytics workspace that answers your data questions in plain English.
                    </p>

                    <!-- Starter Prompt Chips -->
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-3 mt-8 w-full max-w-2xl">
                        <button type="button" onclick="submitPrompt('Top 10 customers by revenue')" class="group text-left px-4 py-3.5 rounded-2xl bg-white hover:bg-[#005F85]/5 border border-clariva-border hover:border-[#005F85]/40 shadow-sm transition-all flex items-start justify-between gap-3">
                            <div>
                                <p class="text-sm font-semibold text-clariva-heading group-hover:text-[#005F85] transition-colors">Top 10 customers by revenue</p>
                                <p class="text-xs text-clariva-muted mt-0.5">See who brings in the most value</p>
                            </div>
                            <svg class="w-4 h-4 text-slate-300 group-hover:text-[#005F85] shrink-0 mt-0.5 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
                        </button>

                        <button type="button" onclick="submitPrompt('Monthly signups this year')" class="group text-left px-4 py-3.5 rounded-2xl bg-white hover:bg-[#005F85]/5 border border-clariva-border hover:border-[#005F85]/40 shadow-sm transition-all flex items-start justify-between gap-3">
                            <div>
                                <p class="text-sm font-semibold text-clariva-heading group-hover:text-[#005F85] transition-colors">Monthly signups this year</p>
                                <p class="text-xs text-clariva-muted mt-0.5">Check how fast your user base is growing</p>
                            </div>
                            <svg class="w-4 h-4 text-slate-300 group-hover:text-[#005F85] shrink-0 mt-0.5 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
                        </button>

                        <button type="button" onclick="submitPrompt('Average order value by region')" class="group text-left px-4 py-3.5 rounded-2xl bg-white hover:bg-[#005F85]/5 border border-clariva-border hover:border-[#005F85]/40 shadow-sm transition-all flex items-start justify-between gap-3">
                            <div>
                                <p class="text-sm font-semibold text-clariva-heading group-hover:text-[#005F85] transition-colors">Average order value by region</p>
                                <p class="text-xs text-clariva-muted mt-0.5">Compare spending across regions</p>
                            </div>
                            <svg class="w-4 h-4 text-slate-300 group-hover:text-[#005F85] shrink-0 mt-0.5 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
                        </button>

                        <button type="button" onclick="submitPrompt('Churn rate last quarter')" class="group text-left px-4 py-3.5 rounded-2xl bg-white hover:bg-[#005F85]/5 border border-clariva-border hover:border-[#005F85]/40 shadow-sm transition-all flex items-start justify-between gap-3">
                            <div>
                                <p class="text-sm font-semibold text-clariva-heading group-hover:text-[#005F85] transition-colors">Churn rate last quarter</p>
                                <p class="text-xs text-clariva-muted mt-0.5">See how well you're keeping customers</p>
                            </div>
                            <svg class="w-4 h-4 text-slate-300 group-hover:text-[#005F85] shrink-0 mt-0.5 transition-colors" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M14 5l7 7m0 0l-7 7m7-7H3"/></svg>
                        </button>
                    </div>
                </section>

                <!-- Dynamic Conversation Container -->
                <div id="conversationList" class="space-y-6 pb-4"></div>
            </div>
        </main>

        <!-- Sticky Bottom Prompt Input Bar -->
        <div class="shrink-0 bg-gradient-to-t from-clariva-bg via-clariva-bg to-transparent pt-2 pb-4 sm:pb-5 px-4 sm:px-6">
            <div class="max-w-4xl mx-auto">
                <!-- Context Pill above Input -->
                <div class="flex items-center justify-between px-1 mb-1.5">
                    <span class="inline-flex items-center gap-1.5 text-[11px] font-medium text-clariva-muted">
                        <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                        Querying <span id="promptDbBadge" class="font-mono text-clariva-heading font-semibold">production_db</span>
                    </span>
                    <span class="text-[11px] text-slate-400 hidden sm:inline">Press <kbd class="px-1.5 py-0.5 rounded bg-white border border-slate-200 font-mono text-[10px]">Enter</kbd> to send</span>
                </div>

                <!-- Rounded Input Container -->
                <form id="askForm" onsubmit="handleFormSubmit(event)" class="flex items-center gap-2 bg-white rounded-2xl border border-clariva-border shadow-sm focus-within:border-[#005F85] focus-within:ring-4 focus-within:ring-[#005F85]/15 p-2 pl-3.5 transition-all">
                    <svg class="w-5 h-5 text-slate-400 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
                        <ellipse cx="12" cy="5" rx="9" ry="3"/><path stroke-linecap="round" stroke-linejoin="round" d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path stroke-linecap="round" stroke-linejoin="round" d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/>
                    </svg>
                    <input
                        id="promptInput"
                        type="text"
                        autocomplete="off"
                        placeholder="Ask a question about your data in plain English..."
                        class="flex-1 bg-transparent text-sm sm:text-[15px] text-clariva-heading placeholder-slate-400 focus:outline-none py-1.5 min-w-0"
                    >
                    <button
                        type="submit"
                        id="sendBtn"
                        class="inline-flex items-center justify-center gap-1.5 px-4 py-2.5 rounded-xl bg-[#005F85] hover:bg-[#004D6B] text-white text-sm font-semibold shadow-sm transition-colors shrink-0 disabled:opacity-50"
                        aria-label="Send question"
                    >
                        <span class="hidden sm:inline">Ask</span>
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2.2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 12h14M12 5l7 7-7 7"/></svg>
                    </button>
                </form>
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
    <div id="toast" class="fixed bottom-24 right-5 z-50 transform translate-y-10 opacity-0 transition-all duration-300 pointer-events-none">
        <div class="flex items-center gap-2.5 px-4 py-2.5 rounded-xl bg-clariva-heading text-white text-sm font-medium shadow-lg">
            <span class="w-2 h-2 rounded-full bg-clariva-sky shrink-0"></span>
            <span id="toastMessage">Done</span>
        </div>
    </div>

    <script>
        let activeDatabase = 'production_db';
        let queryCounter = 0;
        const datasetsStore = {}; // Store table data by card ID for CSV export

        // Realistic Mock Responses for Starter Prompts + Follow-ups
        const MOCK_RESPONSES = {
            'top 10 customers by revenue': {
                summary: 'Your top customers generated $412,600 in total revenue over the past 12 months. Acme Corp leads the list at $94,200, representing 22.8% of top-tier account revenue.',
                sql: `SELECT c.company_name AS customer,
       c.region,
       COUNT(o.id) AS orders,
       ROUND(SUM(o.total_amount), 2) AS total_revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE o.status = 'completed'
GROUP BY c.company_name, c.region
ORDER BY total_revenue DESC
LIMIT 6;`,
                columns: ['Customer', 'Region', 'Orders', 'Total Revenue'],
                rows: [
                    ['Acme Corp', 'North America', 48, '$94,200'],
                    ['Globex Systems', 'Europe', 36, '$78,500'],
                    ['Northwind Labs', 'North America', 29, '$66,400'],
                    ['Initech Cloud', 'Asia-Pacific', 24, '$61,800'],
                    ['Soylent Data', 'Europe', 21, '$57,900'],
                    ['Umbrella AI', 'North America', 18, '$53,800']
                ],
                chart: [
                    { label: 'Acme Corp', value: 94200, display: '$94.2k' },
                    { label: 'Globex', value: 78500, display: '$78.5k' },
                    { label: 'Northwind', value: 66400, display: '$66.4k' },
                    { label: 'Initech', value: 61800, display: '$61.8k' },
                    { label: 'Soylent', value: 57900, display: '$57.9k' },
                    { label: 'Umbrella AI', value: 53800, display: '$53.8k' }
                ],
                followUps: ['Break down by region', 'Compare with last month']
            },
            'monthly signups this year': {
                summary: 'New user signups grew steadily across the year, totaling 14,820 new accounts with a peak of 3,140 signups in June (+24% month-over-month).',
                sql: `SELECT TO_CHAR(created_at, 'Mon YYYY') AS month,
       COUNT(*) AS signups,
       COUNT(*) FILTER (WHERE plan = 'pro') AS pro_signups
FROM users
WHERE created_at >= DATE_TRUNC('year', CURRENT_DATE)
GROUP BY month, DATE_TRUNC('month', created_at)
ORDER BY DATE_TRUNC('month', created_at);`,
                columns: ['Month', 'Total Signups', 'Pro Signups', 'Conversion %'],
                rows: [
                    ['Jan 2026', '1,820', '290', '15.9%'],
                    ['Feb 2026', '2,040', '345', '16.9%'],
                    ['Mar 2026', '2,410', '430', '17.8%'],
                    ['Apr 2026', '2,590', '480', '18.5%'],
                    ['May 2026', '2,820', '540', '19.1%'],
                    ['Jun 2026', '3,140', '635', '20.2%']
                ],
                chart: [
                    { label: 'Jan', value: 1820, display: '1,820' },
                    { label: 'Feb', value: 2040, display: '2,040' },
                    { label: 'Mar', value: 2410, display: '2,410' },
                    { label: 'Apr', value: 2590, display: '2,590' },
                    { label: 'May', value: 2820, display: '2,820' },
                    { label: 'Jun', value: 3140, display: '3,140' }
                ],
                followUps: ['Top 10 customers by revenue', 'Churn rate last quarter']
            },
            'average order value by region': {
                summary: 'North America has the highest average order value (AOV) at $418, followed closely by Europe at $386. Overall company AOV sits at $352.',
                sql: `SELECT c.region,
       COUNT(o.id) AS total_orders,
       ROUND(AVG(o.total_amount), 2) AS avg_order_value
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.status = 'completed'
GROUP BY c.region
ORDER BY avg_order_value DESC;`,
                columns: ['Region', 'Total Orders', 'Avg Order Value', 'Share'],
                rows: [
                    ['North America', '1,420', '$418.00', '38%'],
                    ['Europe', '1,105', '$386.00', '29%'],
                    ['Asia-Pacific', '780', '$342.00', '21%'],
                    ['Latin America', '430', '$264.00', '12%']
                ],
                chart: [
                    { label: 'North America', value: 418, display: '$418' },
                    { label: 'Europe', value: 386, display: '$386' },
                    { label: 'Asia-Pacific', value: 342, display: '$342' },
                    { label: 'Latin America', value: 264, display: '$264' }
                ],
                followUps: ['Break down by region', 'Top 10 customers by revenue']
            },
            'churn rate last quarter': {
                summary: 'Average quarterly churn improved to 2.8% last quarter (down from 3.6% the previous quarter), with Enterprise accounts showing the strongest retention at 0.9% churn.',
                sql: `SELECT plan_tier,
       COUNT(*) FILTER (WHERE status = 'churned') AS churned_accounts,
       ROUND(
         100.0 * COUNT(*) FILTER (WHERE status = 'churned') / COUNT(*),
         2
       ) AS churn_rate_pct
FROM subscriptions
WHERE billing_quarter = '2026-Q3'
GROUP BY plan_tier
ORDER BY churn_rate_pct ASC;`,
                columns: ['Plan Tier', 'Active', 'Churned', 'Churn Rate'],
                rows: [
                    ['Enterprise', '340', '3', '0.9%'],
                    ['Pro', '1,820', '38', '2.1%'],
                    ['Starter', '2,410', '94', '3.9%'],
                    ['Free Trial', '1,150', '52', '4.5%']
                ],
                chart: [
                    { label: 'Enterprise', value: 0.9, display: '0.9%' },
                    { label: 'Pro', value: 2.1, display: '2.1%' },
                    { label: 'Starter', value: 3.9, display: '3.9%' },
                    { label: 'Free Trial', value: 4.5, display: '4.5%' }
                ],
                followUps: ['Monthly signups this year', 'Compare with last month']
            }
        };

        // Smart fallback response for custom questions
        function buildFallbackResponse(question) {
            return {
                summary: `Based on ${activeDatabase}, here is a summary for "${question}". Overall metrics are trending positively, up 14.2% compared to the prior period across 4 active segments.`,
                sql: `SELECT segment,
       COUNT(*) AS record_count,
       ROUND(SUM(metric_value), 2) AS total_value
FROM analytics_summary
WHERE created_at >= CURRENT_DATE - INTERVAL '90 days'
GROUP BY segment
ORDER BY total_value DESC;`,
                columns: ['Segment', 'Records', 'Total Value', 'MoM Change'],
                rows: [
                    ['Enterprise', '412', '$128,400', '+18.4%'],
                    ['Mid-Market', '890', '$96,200', '+12.1%'],
                    ['SMB', '1,640', '$74,900', '+9.6%'],
                    ['Self-Serve', '2,210', '$41,300', '+16.8%']
                ],
                chart: [
                    { label: 'Enterprise', value: 128400, display: '$128.4k' },
                    { label: 'Mid-Market', value: 96200, display: '$96.2k' },
                    { label: 'SMB', value: 74900, display: '$74.9k' },
                    { label: 'Self-Serve', value: 41300, display: '$41.3k' }
                ],
                followUps: ['Break down by region', 'Compare with last month']
            };
        }

        // Light syntax highlighter for SQL string
        function highlightSQL(sql) {
            const keywords = /\b(SELECT|FROM|JOIN|ON|WHERE|GROUP BY|ORDER BY|LIMIT|AS|AND|OR|DESC|ASC|FILTER|INTERVAL|DATE_TRUNC|CURRENT_DATE)\b/g;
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

        // Submit from form
        function handleFormSubmit(e) {
            e.preventDefault();
            const input = document.getElementById('promptInput');
            const text = input.value.trim();
            if (!text) return;
            input.value = '';
            submitPrompt(text);
        }

        // Core flow: User Question -> Step Loading -> Rich Response Card
        function submitPrompt(question) {
            const emptyState = document.getElementById('emptyState');
            const list = document.getElementById('conversationList');
            const clearBtn = document.getElementById('clearChatBtn');
            const scrollArea = document.getElementById('chatScrollArea');

            emptyState.classList.add('hidden');
            clearBtn.classList.remove('hidden');

            const cardId = ++queryCounter;

            // 1. Append User Question Bubble (Right Aligned)
            const userBubble = document.createElement('div');
            userBubble.className = 'flex justify-end animate-fade-up';
            userBubble.innerHTML = `
                <div class="max-w-[85%] sm:max-w-xl px-4 py-2.5 rounded-2xl rounded-tr-sm bg-[#005F85]/10 border border-[#005F85]/25 text-sm sm:text-[15px] font-medium text-clariva-heading shadow-sm">
                    ${escapeHtml(question)}
                </div>
            `;
            list.appendChild(userBubble);

            // 2. Append Loading State Card with animated step-based text
            const loadingCard = document.createElement('div');
            loadingCard.id = `loading-${cardId}`;
            loadingCard.className = 'bg-white rounded-2xl border border-clariva-border p-5 shadow-sm animate-fade-up';
            loadingCard.innerHTML = `
                <div class="flex items-center gap-3">
                    <div class="w-2.5 h-2.5 rounded-full bg-[#005F85] animate-pulse-dot shrink-0"></div>
                    <span id="loading-step-${cardId}" class="text-sm font-medium text-clariva-text">Understanding your question...</span>
                </div>
            `;
            list.appendChild(loadingCard);
            scrollToBottom();

            // Step transitions
            setTimeout(() => {
                const stepEl = document.getElementById(`loading-step-${cardId}`);
                if (stepEl) stepEl.textContent = 'Writing the SQL...';
            }, 450);

            setTimeout(() => {
                const stepEl = document.getElementById(`loading-step-${cardId}`);
                if (stepEl) stepEl.textContent = 'Fetching your answers...';
            }, 950);

            // 3. Replace with full Answer Card
            setTimeout(() => {
                const key = question.toLowerCase().trim();
                const data = MOCK_RESPONSES[key] || buildFallbackResponse(question);
                datasetsStore[cardId] = data;

                const responseHtml = buildResponseCardHTML(cardId, data);
                loadingCard.outerHTML = responseHtml;
                scrollToBottom();
            }, 1450);
        }

        // Build HTML for a complete Answer Card
        function buildResponseCardHTML(id, data) {
            const maxVal = Math.max(...data.chart.map(d => d.value), 1);

            const tableHeaders = data.columns.map(col =>
                `<th class="px-4 py-2.5 text-left text-[11px] font-semibold uppercase tracking-wider text-clariva-muted bg-slate-50 border-b border-clariva-border whitespace-nowrap">${escapeHtml(col)}</th>`
            ).join('');

            const tableRows = data.rows.map(row =>
                `<tr class="hover:bg-sky-50/40 transition-colors border-b border-slate-100 last:border-0">
                    ${row.map((cell, i) => `<td class="px-4 py-2.5 text-sm whitespace-nowrap ${i === 0 ? 'font-medium text-clariva-heading' : 'text-clariva-text'}">${escapeHtml(String(cell))}</td>`).join('')}
                </tr>`
            ).join('');

            const chartBars = data.chart.map(item => {
                const pct = Math.max(8, Math.round((item.value / maxVal) * 100));
                return `
                    <div class="flex flex-col items-center justify-end flex-1 min-w-[44px] h-44 gap-2 group">
                        <span class="text-xs font-semibold text-clariva-heading tabular-nums">${escapeHtml(item.display)}</span>
                        <div class="w-full max-w-[48px] flex-1 flex items-end bg-slate-100/70 rounded-t-lg overflow-hidden">
                            <div class="w-full bg-gradient-to-t from-[#005F85] to-[#0082B3] group-hover:from-[#004D6B] group-hover:to-[#006A94] rounded-t-lg transition-all duration-500" style="height: ${pct}%;"></div>
                        </div>
                        <span class="text-[11px] font-medium text-clariva-muted truncate max-w-[72px]" title="${escapeHtml(item.label)}">${escapeHtml(item.label)}</span>
                    </div>
                `;
            }).join('');

            const followUpChips = data.followUps.map(chip =>
                `<button type="button" onclick="submitPrompt('${escapeHtml(chip).replace(/'/g, "\\'")}')" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-medium bg-white hover:bg-[#005F85]/5 text-clariva-text hover:text-[#005F85] border border-clariva-border hover:border-[#005F85]/40 transition-colors">
                    <span>${escapeHtml(chip)}</span>
                    <svg class="w-3 h-3 text-slate-400" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M9 5l7 7-7 7"/></svg>
                </button>`
            ).join('');

            return `
                <article id="card-${id}" class="bg-white rounded-2xl border border-clariva-border shadow-sm overflow-hidden animate-fade-up">
                    <!-- 1. Natural Language Answer Summary -->
                    <div class="p-5 sm:p-6 pb-4">
                        <div class="flex items-start justify-between gap-3">
                            <p class="text-sm sm:text-[15px] leading-relaxed text-clariva-heading">
                                ${escapeHtml(data.summary)}
                            </p>
                            <span class="shrink-0 inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-50 border border-slate-200 font-mono text-[10px] font-medium text-clariva-muted">
                                ${escapeHtml(activeDatabase)}
                            </span>
                        </div>

                        <!-- 2. View SQL Toggle & Action Toolbar -->
                        <div class="flex flex-wrap items-center justify-between gap-3 mt-4 pt-4 border-t border-slate-100">
                            <button type="button" onclick="toggleSQL(${id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-clariva-muted hover:text-[#005F85] hover:bg-[#005F85]/5 border border-slate-200 hover:border-[#005F85]/30 transition-colors">
                                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M10 20l4-16m4 4l4 4-4 4M6 16l-4-4 4-4"/></svg>
                                <span id="sql-toggle-label-${id}">View SQL</span>
                            </button>

                            <div class="flex items-center gap-2">
                                <!-- Segmented Pill Toggle: Table | Chart -->
                                <div class="inline-flex p-0.5 rounded-lg bg-slate-100 border border-slate-200">
                                    <button type="button" id="tab-table-${id}" onclick="switchResultView(${id}, 'table')" class="px-3 py-1 rounded-md text-xs font-semibold bg-[#005F85] text-white shadow-sm transition-all">
                                        Table
                                    </button>
                                    <button type="button" id="tab-chart-${id}" onclick="switchResultView(${id}, 'chart')" class="px-3 py-1 rounded-md text-xs font-medium text-clariva-muted hover:text-clariva-heading transition-all">
                                        Chart
                                    </button>
                                </div>

                                <!-- Export CSV Button -->
                                <button type="button" onclick="exportCSV(${id})" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-100 border border-slate-200 transition-colors" title="Export CSV">
                                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4"/></svg>
                                    <span class="hidden sm:inline">Export CSV</span>
                                </button>
                            </div>
                        </div>

                        <!-- Collapsible SQL Code Block -->
                        <div id="sql-block-${id}" class="hidden mt-3 rounded-xl bg-slate-50 border border-slate-200 overflow-hidden">
                            <div class="flex items-center justify-between px-3.5 py-2 border-b border-slate-200 bg-slate-100/70">
                                <span class="text-[11px] font-mono font-semibold text-clariva-muted uppercase tracking-wider">Generated SQL</span>
                                <button type="button" id="copy-sql-btn-${id}" onclick="copySQL(${id})" class="inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-semibold text-[#005F85] hover:text-[#004D6B] hover:bg-white transition-colors">
                                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                                    <span>Copy SQL</span>
                                </button>
                            </div>
                            <pre class="p-4 text-xs sm:text-[13px] font-mono leading-relaxed text-clariva-heading overflow-x-auto"><code>${highlightSQL(data.sql)}</code></pre>
                        </div>
                    </div>

                    <!-- 3. Data View: Table or Chart -->
                    <div class="border-t border-slate-100">
                        <!-- Table View -->
                        <div id="view-table-${id}" class="overflow-x-auto">
                            <table class="w-full border-collapse">
                                <thead><tr>${tableHeaders}</tr></thead>
                                <tbody>${tableRows}</tbody>
                            </table>
                        </div>

                        <!-- Pure SVG/CSS Responsive Bar Chart View -->
                        <div id="view-chart-${id}" class="hidden p-5 sm:p-6 bg-white">
                            <div class="flex items-end justify-around gap-3 sm:gap-5 pt-2">
                                ${chartBars}
                            </div>
                        </div>
                    </div>

                    <!-- 4. Follow-Up Suggestion Chips -->
                    <div class="px-5 sm:px-6 py-3.5 bg-slate-50/70 border-t border-slate-100 flex flex-wrap items-center gap-2">
                        <span class="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mr-1">Follow up</span>
                        ${followUpChips}
                    </div>
                </article>
            `;
        }

        // Toggle SQL Code Block visibility
        function toggleSQL(id) {
            const block = document.getElementById(`sql-block-${id}`);
            const label = document.getElementById(`sql-toggle-label-${id}`);
            const isHidden = block.classList.contains('hidden');
            block.classList.toggle('hidden');
            label.textContent = isHidden ? 'Hide SQL' : 'View SQL';
        }

        // Copy SQL using execCommand fallback (iframe safe)
        function copySQL(id) {
            const sqlText = datasetsStore[id]?.sql || '';
            const textarea = document.createElement('textarea');
            textarea.value = sqlText;
            textarea.style.position = 'fixed';
            textarea.style.opacity = '0';
            document.body.appendChild(textarea);
            textarea.select();
            try {
                document.execCommand('copy');
                const btn = document.getElementById(`copy-sql-btn-${id}`);
                btn.innerHTML = `<span class="text-emerald-600">Copied!</span>`;
                setTimeout(() => {
                    btn.innerHTML = `
                        <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z"/></svg>
                        <span>Copy SQL</span>
                    `;
                }, 1800);
            } catch (err) {
                showToast('Could not copy SQL');
            }
            document.body.removeChild(textarea);
        }

        // Switch between Table and Chart view
        function switchResultView(id, view) {
            const tableEl = document.getElementById(`view-table-${id}`);
            const chartEl = document.getElementById(`view-chart-${id}`);
            const tabTable = document.getElementById(`tab-table-${id}`);
            const tabChart = document.getElementById(`tab-chart-${id}`);

            const activeClasses = ['bg-[#005F85]', 'text-white', 'shadow-sm', 'font-semibold'];
            const inactiveClasses = ['text-clariva-muted', 'font-medium'];

            if (view === 'table') {
                tableEl.classList.remove('hidden');
                chartEl.classList.add('hidden');
                tabTable.classList.add(...activeClasses);
                tabTable.classList.remove(...inactiveClasses);
                tabChart.classList.remove(...activeClasses);
                tabChart.classList.add(...inactiveClasses);
            } else {
                chartEl.classList.remove('hidden');
                tableEl.classList.add('hidden');
                tabChart.classList.add(...activeClasses);
                tabChart.classList.remove(...inactiveClasses);
                tabTable.classList.remove(...activeClasses);
                tabTable.classList.add(...inactiveClasses);
            }
        }

        // Export dataset as downloadable CSV
        function exportCSV(id) {
            const data = datasetsStore[id];
            if (!data) return;
            const csvLines = [
                data.columns.join(','),
                ...data.rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(','))
            ];
            const blob = new Blob([csvLines.join('\n')], { type: 'text/csv;charset=utf-8;' });
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `clariva-query-${id}.csv`;
            a.click();
            URL.revokeObjectURL(url);
            showToast('Exported results to CSV');
        }

        // Database Dropdown Logic
        function toggleDbMenu(e) {
            e.stopPropagation();
            document.getElementById('dbDropdownMenu').classList.toggle('hidden');
        }

        function selectDatabase(dbName) {
            activeDatabase = dbName;
            document.getElementById('activeDbLabel').textContent = dbName;
            document.getElementById('promptDbBadge').textContent = dbName;
            document.getElementById('dbDropdownMenu').classList.add('hidden');
            showToast(`Switched to ${dbName}`);
        }

        document.addEventListener('click', () => {
            const menu = document.getElementById('dbDropdownMenu');
            if (menu && !menu.classList.contains('hidden')) {
                menu.classList.add('hidden');
            }
        });

        // Reset back to Empty State
        function resetConversation() {
            document.getElementById('conversationList').innerHTML = '';
            document.getElementById('emptyState').classList.remove('hidden');
            document.getElementById('clearChatBtn').classList.add('hidden');
            document.getElementById('promptInput').focus();
        }

        // Scroll chat container to bottom
        function scrollToBottom() {
            const scrollArea = document.getElementById('chatScrollArea');
            scrollArea.scrollTo({ top: scrollArea.scrollHeight, behavior: 'smooth' });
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
            toast.classList.remove('translate-y-10', 'opacity-0');
            clearTimeout(toastTimer);
            toastTimer = setTimeout(() => {
                toast.classList.add('translate-y-10', 'opacity-0');
            }, 2600);
        }

        // Simple HTML escaper
        function escapeHtml(str) {
            return str
                .replace(/&/g, '&amp;')
                .replace(/</g, '&lt;')
                .replace(/>/g, '&gt;')
                .replace(/"/g, '&quot;');
        }
    </script>
</body>
</html> 