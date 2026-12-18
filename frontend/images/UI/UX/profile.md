1. refer the ui design @profile.png
and refer this code for ui
want sidebar cotent like ask, home, history , in last profile

<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Profile — Clariva Text-to-SQL</title>
    <!-- Tailwind CSS -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Google Fonts: Inter -->
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
    <script>
        tailwind.config = {
            theme: {
                extend: {
                    fontFamily: {
                        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
                    },
                    colors: {
                        clariva: {
                            light: '#e0f2fe',
                            sky: '#38bdf8',
                            blue: '#0ea5e9',
                            dark: '#0284c7',
                            heading: '#2d3748',
                            text: '#334155',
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
    </style>
</head>
<body class="bg-clariva-bg text-clariva-text font-sans antialiased min-h-screen flex">

    <!-- Mobile Sidebar Backdrop -->
    <div id="sidebarBackdrop" class="fixed inset-0 bg-slate-900/40 backdrop-blur-[1px] z-30 hidden lg:hidden" onclick="toggleSidebar(false)"></div>

    <!-- Fixed Left Sidebar Navigation -->
    <aside id="sidebar" class="fixed inset-y-0 left-0 z-40 w-64 bg-white border-r border-clariva-border flex flex-col transform -translate-x-full lg:translate-x-0 transition-transform duration-200 ease-in-out">
        <!-- Brand Logo Header -->
        <div class="h-16 px-5 flex items-center justify-between border-b border-slate-100 shrink-0">
            <a href="#" class="flex items-center gap-2.5 group focus:outline-none">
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
            <a href="#" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M8 9l3 3-3 3m5 0h3M5 20h14a2 2 0 002-2V6a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z"/></svg>
                <span>Query Workspace</span>
            </a>

            <a href="#" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8V11h-8v10zm0-18v6h8V3h-8z"/></svg>
                <span>Dashboards</span>
            </a>

            <a href="#" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path stroke-linecap="round" stroke-linejoin="round" d="M21 12c0 1.66-4 3-9 3s-9-1.34-9-3"/><path stroke-linecap="round" stroke-linejoin="round" d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/></svg>
                <span>Data Sources</span>
            </a>

            <a href="#" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium text-clariva-muted hover:text-clariva-heading hover:bg-slate-50 transition-colors">
                <svg class="w-5 h-5 shrink-0" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M5 5a2 2 0 012-2h10a2 2 0 012 2v16l-7-3.5L5 21V5z"/></svg>
                <span>Saved Queries</span>
            </a>

            <div class="pt-3 mt-3 border-t border-slate-100">
                <p class="px-3 mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">Account</p>
                <!-- Active Profile Link -->
                <a href="#" class="flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-semibold bg-sky-50 text-clariva-dark border border-sky-100 transition-colors">
                    <svg class="w-5 h-5 shrink-0 text-clariva-dark" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"/></svg>
                    <span>Profile</span>
                </a>
            </div>
        </nav>

        <!-- Sidebar Bottom: Compact User Card -->
        <div class="p-3 border-t border-slate-100 shrink-0">
            <div class="flex items-center gap-3 p-2.5 rounded-xl bg-slate-50 border border-slate-100">
                <img id="sidebarAvatar" src="https://placehold.co/80x80/e0f2fe/0284c7?text=AR" alt="Alex Rivera" class="w-9 h-9 rounded-full object-cover ring-2 ring-sky-200 shrink-0">
                <div class="min-w-0 flex-1">
                    <p class="text-sm font-semibold text-clariva-heading truncate">Alex Rivera</p>
                    <p class="text-xs text-clariva-muted truncate">alex.rivera@clariva.io</p>
                </div>
            </div>
        </div>
    </aside>

    <!-- Main Workspace Area -->
    <div class="flex-1 lg:pl-64 flex flex-col min-w-0">

        <!-- Mobile-only Header Bar -->
        <header class="lg:hidden sticky top-0 z-20 h-14 px-4 bg-white/95 backdrop-blur border-b border-clariva-border flex items-center justify-between">
            <button onclick="toggleSidebar(true)" class="p-2 -ml-2 rounded-lg text-slate-600 hover:bg-slate-100" aria-label="Open menu">
                <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M4 6h16M4 12h16M4 18h16"/></svg>
            </button>
            <span class="text-base font-bold text-clariva-heading tracking-tight">Clariva</span>
            <img id="mobileHeaderAvatar" src="https://placehold.co/64x64/e0f2fe/0284c7?text=AR" alt="Alex Rivera" class="w-8 h-8 rounded-full object-cover ring-1 ring-sky-200">
        </header>

        <!-- Main Content Container -->
        <main class="flex-1 max-w-4xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">

            <!-- Page Heading -->
            <div>
                <h1 class="text-2xl font-bold text-clariva-heading tracking-tight">Profile</h1>
                <p class="text-sm text-clariva-muted mt-0.5">Your account information and workspace summary</p>
            </div>

            <!-- Profile Header Card (Avatar + Identity + Quick Read-Only Stats) -->
            <section class="bg-white rounded-2xl border border-clariva-border shadow-sm p-6 sm:p-8">
                <div class="flex flex-col md:flex-row md:items-center justify-between gap-6">
                    <!-- Avatar + Name & Email -->
                    <div class="flex flex-col sm:flex-row sm:items-center gap-5">
                        <div class="relative w-20 h-20 shrink-0">
                            <img id="profileAvatar" src="https://placehold.co/160x160/e0f2fe/0284c7?text=AR" alt="Alex Rivera" class="w-20 h-20 rounded-full object-cover ring-4 ring-sky-50 border border-sky-200">
                            <label for="avatarInput" class="absolute -bottom-1 -right-1 w-8 h-8 rounded-full bg-white border border-slate-200 shadow-sm flex items-center justify-center text-clariva-dark hover:bg-sky-50 cursor-pointer transition-colors" title="Change Photo">
                                <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z"/><circle cx="12" cy="13" r="3"/></svg>
                            </label>
                            <input type="file" id="avatarInput" accept="image/*" class="hidden">
                        </div>
                        <div class="space-y-1">
                            <h2 class="text-xl font-bold text-clariva-heading">Alex Rivera</h2>
                            <p class="text-sm text-clariva-muted">alex.rivera@clariva.io</p>
                            <div class="pt-1">
                                <button type="button" onclick="document.getElementById('avatarInput').click()" class="text-xs font-semibold text-clariva-blue hover:text-clariva-dark transition-colors">
                                    Change Photo
                                </button>
                            </div>
                        </div>
                    </div>

                    <!-- Quick Read-Only Stats -->
                    <div class="grid grid-cols-3 gap-3 shrink-0">
                        <div class="px-4 py-3 rounded-xl bg-clariva-bg border border-clariva-border text-center">
                            <p class="text-lg font-bold text-clariva-heading leading-tight">1,284</p>
                            <p class="text-[11px] font-medium text-clariva-muted mt-0.5">Queries Run</p>
                        </div>
                        <div class="px-4 py-3 rounded-xl bg-clariva-bg border border-clariva-border text-center">
                            <p class="text-lg font-bold text-clariva-heading leading-tight">3</p>
                            <p class="text-[11px] font-medium text-clariva-muted mt-0.5">Connected DBs</p>
                        </div>
                        <div class="px-4 py-3 rounded-xl bg-clariva-bg border border-clariva-border text-center">
                            <p class="text-lg font-bold text-clariva-heading leading-tight">24</p>
                            <p class="text-[11px] font-medium text-clariva-muted mt-0.5">Saved Queries</p>
                        </div>
                    </div>
                </div>
            </section>

            <!-- Simplified Personal Info Card (Read-Only) -->
            <section class="bg-white rounded-2xl border border-clariva-border shadow-sm overflow-hidden">
                <div class="px-6 py-4 border-b border-slate-100">
                    <h3 class="text-base font-semibold text-clariva-heading">Personal Information</h3>
                    <p class="text-xs text-clariva-muted mt-0.5">Basic details associated with your Clariva account</p>
                </div>

                <div class="divide-y divide-slate-100">
                    <div class="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                        <span class="text-sm font-medium text-clariva-muted">Full Name</span>
                        <span class="text-sm font-semibold text-clariva-heading">Alex Rivera</span>
                    </div>
                    <div class="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                        <span class="text-sm font-medium text-clariva-muted">Email Address</span>
                        <span class="text-sm font-semibold text-clariva-heading">alex.rivera@clariva.io</span>
                    </div>
                    <div class="px-6 py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-1">
                        <span class="text-sm font-medium text-clariva-muted">Account Status</span>
                        <span class="inline-flex items-center gap-1.5 self-start sm:self-auto px-2.5 py-1 rounded-full text-xs font-semibold bg-emerald-50 text-emerald-700 border border-emerald-200">
                            <span class="w-1.5 h-1.5 rounded-full bg-emerald-500"></span>
                            Active Member
                        </span>
                    </div>
                </div>

                <!-- Sign Out Action Footer -->
                <div class="px-6 py-5 bg-slate-50/70 border-t border-slate-100 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                    <p class="text-xs text-clariva-muted">Signed in to your Clariva workspace on this device.</p>
                    <button type="button" onclick="openSignOutModal()" class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-rose-600 bg-rose-50 hover:bg-rose-100 border border-rose-200 transition-colors shrink-0">
                        <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1"/></svg>
                        <span>Sign Out</span>
                    </button>
                </div>
            </section>

        </main>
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
    <div id="toast" class="fixed bottom-5 right-5 z-50 transform translate-y-16 opacity-0 transition-all duration-300 pointer-events-none">
        <div class="flex items-center gap-2.5 px-4 py-3 rounded-xl bg-clariva-heading text-white text-sm font-medium shadow-lg">
            <span class="w-2 h-2 rounded-full bg-clariva-sky shrink-0"></span>
            <span id="toastMessage">Updated!</span>
        </div>
    </div>

    <script>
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

        // Toast Notification Helper
        let toastTimeout;
        function showToast(message) {
            const toast = document.getElementById('toast');
            document.getElementById('toastMessage').textContent = message;
            toast.classList.remove('translate-y-16', 'opacity-0');
            clearTimeout(toastTimeout);
            toastTimeout = setTimeout(() => {
                toast.classList.add('translate-y-16', 'opacity-0');
            }, 2800);
        }

        // Avatar Upload Preview
        document.getElementById('avatarInput').addEventListener('change', (e) => {
            const file = e.target.files[0];
            if (!file) return;
            const reader = new FileReader();
            reader.onload = (ev) => {
                const src = ev.target.result;
                document.getElementById('profileAvatar').src = src;
                document.getElementById('sidebarAvatar').src = src;
                document.getElementById('mobileHeaderAvatar').src = src;
                showToast('Profile photo updated!');
            };
            reader.readAsDataURL(file);
        });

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
            showToast('Signed out of Clariva workspace');
        }
    </script>
</body>
</html>