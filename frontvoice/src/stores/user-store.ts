import { defineStore } from 'pinia'
import { apiRequest, getStoredToken, setStoredToken } from '../services/api'

export interface AuthUser {
  id: number
  name: string
  email: string
  birthdate: string | null
  description: string
  org: number | null
  org_name: string | null
  created_at: string
}

export const useUserStore = defineStore('user', {
  state: () => ({
    user: null as AuthUser | null,
    token: getStoredToken(),
    userName: localStorage.getItem('unespvoice_user_name') || 'Researcher',
    email: localStorage.getItem('unespvoice_user_email') || '',
    memberSince: '',
    pfp: '',
    is2FAEnabled: false,
  }),

  getters: {
    isAuthenticated: (state) => Boolean(state.token && state.user),
    userId: (state) => state.user?.id ?? null,
    orgId: (state) => state.user?.org ?? null,
  },

  actions: {
    applyAuth(token: string, user: AuthUser) {
      this.token = token
      this.user = user
      this.userName = user.name
      this.email = user.email
      this.memberSince = user.created_at ? user.created_at.slice(0, 10) : ''
      setStoredToken(token)
      localStorage.setItem('unespvoice_user_name', user.name)
      localStorage.setItem('unespvoice_user_email', user.email)
    },

    async login(email: string, password: string) {
      const res = await apiRequest<{ token: string; user: AuthUser }>('/auth/login/', {
        method: 'POST',
        body: JSON.stringify({ email, password }),
      })
      this.applyAuth(res.token, res.user)
      return res.user
    },

    async register(payload: { name: string; email: string; password: string; org?: number | null; description?: string }) {
      const res = await apiRequest<{ token: string; user: AuthUser }>('/auth/register/', {
        method: 'POST',
        body: JSON.stringify(payload),
      })
      this.applyAuth(res.token, res.user)
      return res.user
    },

    async fetchMe() {
      if (!this.token) return null
      try {
        const user = await apiRequest<AuthUser>('/auth/me/')
        this.user = user
        this.userName = user.name
        this.email = user.email
        return user
      } catch {
        this.clearSession()
        return null
      }
    },

    clearSession() {
      this.token = null
      this.user = null
      setStoredToken(null)
      localStorage.removeItem('unespvoice_user_name')
      localStorage.removeItem('unespvoice_user_email')
    },

    async logout() {
      try {
        if (this.token) {
          await apiRequest('/auth/logout/', { method: 'POST' })
        }
      } finally {
        this.clearSession()
      }
    },

    toggle2FA() {
      this.is2FAEnabled = !this.is2FAEnabled
    },

    changeUserName(userName: string) {
      this.userName = userName
    },
  },
})
