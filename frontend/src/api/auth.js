import api from './client.js'

/** All authentication and account API calls in one place. */

export const fetchSession = () => api.get('/auth/session/').then((r) => r.data)

/*
 * Signing in and signing up both end with a 6-digit code emailed to the user.
 * login() and register() therefore return `verification` details (masked
 * email, seconds until the code expires / can be resent), not a user.
 * verifyCode() is what actually signs the user in and returns them.
 */
export const login = (email, password) =>
  api.post('/auth/login/', { email, password }).then((r) => r.data.verification)

export const register = (data) => api.post('/auth/register/', data).then((r) => r.data.verification)

export const verifyCode = (code) => api.post('/auth/code/verify/', { code }).then((r) => r.data.user)

export const resendCode = () => api.post('/auth/code/resend/').then((r) => r.data.verification)

export const cancelCode = () => api.post('/auth/code/cancel/')

export const logout = () => api.post('/auth/logout/')

export const updateProfile = (data) => api.patch('/accounts/profile/', data).then((r) => r.data)

export const changePassword = (currentPassword, newPassword) =>
  api.post('/auth/password/change/', {
    current_password: currentPassword,
    new_password: newPassword,
  }).then((r) => r.data)

export const requestPasswordReset = (email) =>
  api.post('/auth/password/reset/', { email }).then((r) => r.data)

export const confirmPasswordReset = (uid, token, newPassword) =>
  api.post('/auth/password/reset/confirm/', { uid, token, new_password: newPassword }).then((r) => r.data)

/*
 * Continue with Google (apps/accounts/google.py). No emailed code: Google has
 * already checked the person.
 *   googleSignIn() → { user } when signed in, or { needs_signup, profile } for
 *   someone new, who then picks a role and phone via completeGoogleSignup().
 */
export const fetchGoogleConfig = () => api.get('/auth/google/config/').then((r) => r.data)

export const googleSignIn = (credential) => api.post('/auth/google/', { credential }).then((r) => r.data)

export const fetchGoogleSignup = () => api.get('/auth/google/signup/').then((r) => r.data.profile)

export const completeGoogleSignup = (data) => api.post('/auth/google/signup/', data).then((r) => r.data.user)
