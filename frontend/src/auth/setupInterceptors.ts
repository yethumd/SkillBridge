import { AxiosError, type InternalAxiosRequestConfig } from 'axios'
import { api } from '../api/client'
import { refreshSession } from './authApi'
import { getAccessToken } from './tokenStore'

type RetriableConfig = InternalAxiosRequestConfig & { _sbRetried?: boolean }

const isAuthCall = (url?: string) => (url ?? '').startsWith('/auth/')

let installed = false

/**
 * Adds the access token to every API call on the shared `api` instance, and on a 401
 * refreshes the session once and retries. If that fails too, `onSignedOut` runs.
 */
export function setupInterceptors(onSignedOut: () => void): void {
  if (installed) return
  installed = true

  api.interceptors.request.use((config) => {
    const token = getAccessToken()
    if (token && !isAuthCall(config.url)) config.headers.set('Authorization', `Bearer ${token}`)
    return config
  })

  api.interceptors.response.use(undefined, async (error: unknown) => {
    const config = (error as AxiosError).config as RetriableConfig | undefined
    const expired = error instanceof AxiosError && error.response?.status === 401
    if (!expired || !config || config._sbRetried || isAuthCall(config.url)) throw error

    config._sbRetried = true
    const user = await refreshSession()
    if (!user) {
      onSignedOut()
      throw error
    }
    return api(config) // the request interceptor adds the new token
  })
}
