import { vi } from 'vitest'

export const MOCK_USER_ID = 'user_test_clerk_123'
export const MOCK_AUTH_TOKEN = 'test-token'

function createMockUser(overrides = {}) {
  const firstName = overrides.firstName ?? 'Aarav'
  const lastName = overrides.lastName ?? 'Sharma'
  const fullName =
    overrides.fullName ?? ([firstName, lastName].filter(Boolean).join(' ') || 'Aarav Sharma')
  const emailAddress = overrides.emailAddress ?? 'aarav@clarivo.app'

  const user = {
    id: overrides.id ?? MOCK_USER_ID,
    firstName,
    lastName,
    fullName,
    imageUrl: overrides.imageUrl ?? 'https://example.com/avatar.png',
    primaryEmailAddress: { emailAddress },
    primaryEmailAddressId: 'email_1',
    emailAddresses: [{ id: 'email_1', emailAddress }],
    publicMetadata: { role: 'Admin', ...(overrides.publicMetadata ?? {}) },
    update: vi.fn(async () => user),
    updatePassword: vi.fn(async () => user),
  }
  return user
}

function createSignInResource() {
  const signIn = {
    status: 'needs_first_factor',
    supportedSecondFactors: [{ strategy: 'email_code' }],
    password: vi.fn(async () => ({ error: null })),
    create: vi.fn(async () => ({ error: null })),
    reset: vi.fn(async () => undefined),
    finalize: vi.fn(async () => ({ error: null })),
    mfa: {
      sendEmailCode: vi.fn(async () => ({ error: null })),
      verifyEmailCode: vi.fn(async () => ({ error: null })),
    },
    resetPasswordEmailCode: {
      sendCode: vi.fn(async () => ({ error: null })),
      verifyCode: vi.fn(async () => ({ error: null })),
      submitPassword: vi.fn(async () => ({ error: null })),
    },
  }
  return signIn
}

function createSignUpResource() {
  const signUp = {
    status: 'missing_requirements',
    password: vi.fn(async () => ({ error: null })),
    reset: vi.fn(async () => undefined),
    finalize: vi.fn(async () => ({ error: null })),
    verifications: {
      sendEmailCode: vi.fn(async () => ({ error: null })),
      verifyEmailCode: vi.fn(async () => ({ error: null })),
    },
  }
  return signUp
}

const state = {
  isLoaded: true,
  isSignedIn: true,
  token: MOCK_AUTH_TOKEN,
  user: createMockUser(),
  signIn: createSignInResource(),
  signUp: createSignUpResource(),
  errors: { fields: {}, global: [] },
  fetchStatus: 'idle',
}

export const mockClerkState = state

const getToken = async () => (state.isSignedIn ? state.token : null)
const signOut = vi.fn(async () => {
  state.isSignedIn = false
  state.user = null
})

export function resetMockClerk(overrides = {}) {
  state.isLoaded = overrides.isLoaded ?? true
  state.isSignedIn = overrides.isSignedIn ?? true
  state.token = overrides.token ?? MOCK_AUTH_TOKEN
  state.user = state.isSignedIn ? createMockUser(overrides.user) : null
  state.signIn = createSignInResource()
  state.signUp = createSignUpResource()
  state.errors = { fields: {}, global: [] }
  state.fetchStatus = 'idle'
  getToken.mockClear?.()
  signOut.mockClear()
}

export function setMockClerk(overrides = {}) {
  if ('isLoaded' in overrides) state.isLoaded = overrides.isLoaded
  if ('isSignedIn' in overrides) {
    state.isSignedIn = overrides.isSignedIn
    if (!overrides.isSignedIn) state.user = null
  }
  if ('token' in overrides) state.token = overrides.token
  if ('user' in overrides) {
    state.user = overrides.user ? createMockUser(overrides.user) : null
  }
}

export function ClerkProvider({ children }) {
  return children
}

export function useAuth() {
  return {
    isLoaded: state.isLoaded,
    isSignedIn: state.isSignedIn,
    getToken,
  }
}

export function useUser() {
  return {
    isLoaded: state.isLoaded,
    isSignedIn: state.isSignedIn,
    user: state.user,
  }
}

export function useClerk() {
  return { signOut }
}

export function useSignIn() {
  return {
    signIn: state.signIn,
    errors: state.errors,
    fetchStatus: state.fetchStatus,
  }
}

export function useSignUp() {
  return {
    signUp: state.signUp,
    errors: state.errors,
    fetchStatus: state.fetchStatus,
  }
}
