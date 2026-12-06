import api from './client.js'

/** All authentication and account API calls in one place. */

export const fetchSession = () => api.get('/auth/session/').then((r) => r.data)

export const login = (email, password) =>
  api.post('/auth/login/', { email, password }).then((r) => r.data.user)

export const register = (data) => api.post('/auth/register/', data).then((r) => r.data.user)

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
