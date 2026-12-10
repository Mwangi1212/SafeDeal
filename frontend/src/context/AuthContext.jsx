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
 *
 * pending: while someone is between "password accepted" (or "account
 * created") and "code accepted", the details the code page needs: masked
 * email, purpose, seconds until the code expires / can be resent. They are
 * still 'anonymous' until verifyCode() succeeds.
 */
const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [status, setStatus] = useState('loading')
  const [pending, setPending] = useState(null)

  const applySession = useCallback((session) => {
    setUser(session.user)
    setStatus(session.is_authenticated ? 'authenticated' : 'anonymous')
    setPending(session.pending_verification ?? null)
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

  // Step 1: password (or new account). Not signed in yet: a code is emailed.
  const login = useCallback(async (email, password) => {
    const verification = await authApi.login(email, password)
    setPending(verification)
    return verification
  }, [])

  const register = useCallback(async (data) => {
    const verification = await authApi.register(data)
    setPending(verification)
    return verification
  }, [])

  // Continue with Google: the server has already signed this user in.
  const signedInWith = useCallback((signedIn) => {
    setUser(signedIn)
    setStatus('authenticated')
    setPending(null)
  }, [])

  // Step 2: the emailed code. This is what really signs the user in.
  const verifyCode = useCallback(async (code) => {
    const signedIn = await authApi.verifyCode(code)
    setUser(signedIn)
    setStatus('authenticated')
    setPending(null)
    return signedIn
  }, [])

  const resendCode = useCallback(async () => {
    const verification = await authApi.resendCode()
    setPending(verification)
    return verification
  }, [])

  const cancelVerification = useCallback(async () => {
    try {
      await authApi.cancelCode()
    } finally {
      setPending(null)
    }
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
      pending,
      isAuthenticated: status === 'authenticated',
      login,
      register,
      verifyCode,
      resendCode,
      cancelVerification,
      logout,
      signedInWith,
      setUser,
      refreshSession,
    }),
    [user, status, pending, login, register, verifyCode, resendCode, cancelVerification, logout, signedInWith, refreshSession],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
