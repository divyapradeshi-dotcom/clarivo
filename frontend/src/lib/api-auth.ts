type TokenProvider = () => Promise<string | null> | string | null
type UnauthorizedHandler = () => void | Promise<void>

let tokenProvider: TokenProvider | null = null
let unauthorizedHandler: UnauthorizedHandler | null = null

export function configureApiAuth(handlers: {
  getToken?: TokenProvider | null
  onUnauthorized?: UnauthorizedHandler | null
}): void {
  if ('getToken' in handlers) {
    tokenProvider = handlers.getToken ?? null
  }
  if ('onUnauthorized' in handlers) {
    unauthorizedHandler = handlers.onUnauthorized ?? null
  }
}

export async function getApiAuthToken(): Promise<string | null> {
  if (!tokenProvider) return null
  try {
    const token = await tokenProvider()
    return typeof token === 'string' && token.trim() ? token : null
  } catch {
    return null
  }
}

export function handleApiUnauthorized(): void {
  if (unauthorizedHandler) {
    try {
      void Promise.resolve(unauthorizedHandler()).catch(() => {})
    } catch {
      // Ignore handler failures; the caller still receives a 401 error.
    }
    return
  }
  if (typeof window !== 'undefined') {
    window.location.assign('/sign-in')
  }
}
