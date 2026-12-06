import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'

import * as authApi from '../api/auth.js'
import api from '../api/client.js'

/**
 * Shares "who is signed in" with every component.
 *
 * The browser's session cookie is the real credential and JavaScript cannot
 * read it. This context only keeps a copy of the user's public details, asked
 * from the server on start-up. The server re-checks permissions on every
 * request regardless of what this context says.
 *
 * status: 'loading' → checking the session
 *         'authenticated' | 'anonymous'
 */
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState('loading')

  const applySession = useCallback((session) => {
    setUser(session.user)
    setStatus(session.is_authenticated ? 'authenticated' : 'anonymous')
  }, [])

  const refreshSession = useCallback(async () => {
    try {
      applySession(await authApi.fetchSession())
    } catch {
      applySession({ is_authenticated: false, user: null })
    }
  }, [applySession])

  // On start-up: ask the server whether this browser is signed in.
  // (The same call also sets the CSRF cookie.)
  useEffect(() => {
    refreshSession()
  }, [refreshSession])

  // If the session expires while the app is open, the API answers 403.
  // Re-check the session so the UI sends the user back to the login page.
  useEffect(() => {
    const id = api.interceptors.response.use(undefined, (error) => {
      const url = error.config?.url ?? ''
      if (error.response?.status === 403 && !url.startsWith('/auth/')) refreshSession()
      return Promise.reject(error)
    })
    return () => api.interceptors.response.eject(id)
  }, [refreshSession])

  const login = useCallback(async (email, password) => {
    const loggedIn = await authApi.login(email, password)
    setUser(loggedIn)
    setStatus('authenticated')
    return loggedIn
  }, [])

  const register = useCallback(async (data) => {
    const created = await authApi.register(data)
    setUser(created)
    setStatus('authenticated')
    return created
  }, [])

  const logout = useCallback(async () => {
    try {
      await authApi.logout()
    } finally {
      setUser(null)
      setStatus('anonymous')
    }
  }, [])

  const value = useMemo(
    () => ({
      user,
      status,
      isAuthenticated: status === 'authenticated',
      login,
      register,
      logout,
      setUser,
      refreshSession,
    }),
    [user, status, login, register, logout, refreshSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
