// The access token lives in memory only: never in localStorage or sessionStorage, where any
// injected script could read it. A page reload restores it from the httpOnly refresh cookie.

let accessToken: string | null = null

export function getAccessToken(): string | null {
  return accessToken
}

export function setAccessToken(token: string | null): void {
  accessToken = token
}
