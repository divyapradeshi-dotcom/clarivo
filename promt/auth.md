# TASK
Add Clerk authentication to my existing Vite + React + TypeScript app (React Router, shadcn/ui, sidebar layout with routes /home, /history, /dashboard, /profile, /ask). Do not change the existing UI design, only wire up auth.

# FIRST: CHECK CURRENT DOCS
Clerk's SDK changes often. Before coding, read the current React (Vite) quickstart at https://clerk.com/docs/react/getting-started/quickstart and use what it says.
- Install `@clerk/react` (the current package). If the docs say otherwise, follow the docs.
- Use the docs' current gating component (`<Show when="signed-in">` / `<Show when="signed-out">`). If the installed version still uses `<SignedIn>/<SignedOut>`, use those.
- Do not use Next.js or Clerk Next.js APIs (no middleware.ts, no `@clerk/nextjs`).

# SETUP
1. `npm install @clerk/react`
2. Add to `.env.local` (and a `.env.example` with an empty value):
   `VITE_CLERK_PUBLISHABLE_KEY=`
   Never put the Clerk Secret Key in the Vite frontend. It only goes in the backend `.env`.
3. In `src/main.tsx`: read `import.meta.env.VITE_CLERK_PUBLISHABLE_KEY`, throw a clear error if missing, and wrap the app in `<ClerkProvider publishableKey={...} afterSignOutUrl="/sign-in">`.
4. Use Clerk's React Router integration for navigation: pass `routerPush` / `routerReplace` (via `useNavigate`) to `ClerkProvider` so Clerk doesn't do full page reloads.

# ROUTES
Public:
- `/sign-in/*` renders Clerk's `<SignIn routing="path" path="/sign-in" signUpUrl="/sign-up" />`
- `/sign-up/*` renders Clerk's `<SignUp routing="path" path="/sign-up" signInUrl="/sign-in" />`
  (Center each in a clean, light page matching my design tokens, with `appearance` set so colors, radius and font match the shadcn theme.)

Protected (require login): `/home`, `/history`, `/dashboard`, `/profile`, `/ask`
- Create `src/components/protected-route.tsx`: while Clerk is loading (`isLoaded` false) show a full-page Skeleton/spinner; if signed out, `<Navigate to="/sign-in" replace />` and remember the page the user wanted (redirect back after login); otherwise render `<Outlet />`.
- Wrap the sidebar layout route with `ProtectedRoute` so every page inside is protected.
- Signed-in users who visit /sign-in or /sign-up are redirected to `/home`.
- Set `signInFallbackRedirectUrl="/home"` and `signUpFallbackRedirectUrl="/home"`.

# UI INTEGRATION
- Sidebar footer: replace the placeholder user with real data from `useUser()` (avatar `user.imageUrl`, `user.fullName`, `user.primaryEmailAddress?.emailAddress`). Add a dropdown with "Profile" (/profile) and "Sign out" (`useClerk().signOut()`).
- `/home` greeting uses `user.firstName`.
- `/profile`: use Clerk's `<UserProfile routing="path" path="/profile" />` inside the Tabs "Account/Security" area, styled via `appearance`, OR build custom forms with `user.update()` and `user.updatePassword()`. Ask me which I prefer.
- Show a loading state until `isLoaded` is true. Never flash protected content or the sign-in page.
- All `/history` and chat history in `/ask` must be saved per user (key by `user.id`).

# CALLING MY BACKEND (/api/ask and others)
- Get the token with `const { getToken } = useAuth()` and send `Authorization: Bearer ${await getToken()}` on every request.
- Update `src/lib/api.ts` so every function adds this header automatically. On a 401 response, call `signOut()` / redirect to `/sign-in`.

# BACKEND VERIFICATION (separate server)
Stack: {{ Express/Node or FastAPI }}
- Node/Express: use `@clerk/express` (`clerkMiddleware()` + `getAuth(req)`), or `verifyToken` from `@clerk/backend`. Python: use the official Clerk Python SDK (`clerk-backend-api`) to authenticate the request.
- Put the check on every /api route. If there is no valid session, return 401.
- Read `userId` from the verified token and use it to: save each question/SQL/answer to the history table, apply per-user rate limiting, and apply the user's role/permissions to which tables they may query.
- Env vars (backend only): `CLERK_SECRET_KEY`, `CLERK_PUBLISHABLE_KEY`. Never commit them, and set CORS to allow only my frontend origin.
- Never trust a `userId` sent in the request body. Only use the one from the verified token.

# OPTIONAL (ask me first)
- Roles (admin / member) via Clerk `publicMetadata.role` to restrict some pages.
- Organizations / multi-tenant with Clerk Organizations.
- Social logins (Google, GitHub). These are enabled in the Clerk Dashboard, no code needed.

# QUALITY BAR
- No TypeScript errors, no console warnings.
- No hardcoded keys anywhere. `.env.local` is in `.gitignore`.
- Keep the code in these files: `main.tsx`, `router.tsx`, `components/protected-route.tsx`, `pages/sign-in.tsx`, `pages/sign-up.tsx`, `lib/api.ts`.
- Light, clean theme must stay the same, including the Clerk components via `appearance`.

# BEFORE YOU CODE
Ask me one short question at a time (with options) if needed:
1. Which sign-in methods should be on? (email, Google, GitHub)
2. /profile: Clerk's prebuilt `<UserProfile />` or custom forms?
3. Do I need roles/admin pages?

# OUTPUT ORDER
1. Install + env + ClerkProvider
2. Sign-in / sign-up pages
3. ProtectedRoute + router changes
4. Sidebar user menu + sign out
5. Token on API calls + backend verification

# LOGIN / AUTH DESIGN REFERENCE (MUST FOLLOW)
I have design files for the login/auth screens:
- `design/image.png`
- `design/login_design`

Open and study both files BEFORE writing any auth UI. The sign-in and sign-up screens must match this design as closely as possible: layout, spacing, colors, fonts, border radius, shadows, button styles, input styles, icons, illustrations/images, text and copy, and error and loading states.

## How to build it
1. Extract the design details first (colors, fonts, sizes, spacing, layout structure) and show me a short summary. Map the colors to my existing shadcn tokens. If a color has no token, add a CSS variable instead of hardcoding hex.
2. Pick the implementation:
   - If the design can be reproduced with Clerk's prebuilt `<SignIn />` / `<SignUp />` using the `appearance` prop (variables + elements), use that.
   - If the design needs a different layout (split screen, hero image, custom fields, custom order), build custom pages with Clerk's hooks (`useSignIn`, `useSignUp`) and shadcn components (Input, Button, Label, Card).
   - Tell me which option you chose and why before you start.
3. Cover every screen in the design: sign in, sign up, forgot password, email verification code, and social login buttons (Google/GitHub), if they appear in the files.
4. Keep the design responsive (mobile, tablet, desktop), even if the design only shows desktop.
5. Add form validation (react-hook-form + zod) with inline error messages, loading state on the submit button, and show/hide password toggle.
6. Use images or illustrations from the design files only if they are provided. If an asset is missing, use a placeholder and tell me what is missing.
7. If the design is unclear or conflicts with my light, clean theme, ask me ONE short question with options before continuing.

## Done when
- Side by side, the built screens look the same as `image.png` / `login_design`.
- Auth still works: sign in, sign up, sign out, protected routes redirect, and redirect back after login.