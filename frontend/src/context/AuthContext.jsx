import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import api from '../api/client'

const AuthContext = createContext(null)

const TOKEN_KEY = 'krikbuzz_token'
const USER_KEY = 'krikbuzz_user'

export function AuthProvider({ children }) {
  const [token, setToken] = useState(() => localStorage.getItem(TOKEN_KEY) || null)
  const [user, setUser] = useState(() => {
    try {
      const saved = localStorage.getItem(USER_KEY)
      return saved ? JSON.parse(saved) : null
    } catch {
      return null
    }
  })
  const [loading, setLoading] = useState(Boolean(localStorage.getItem(TOKEN_KEY)))

  const persistSession = useCallback((newToken, newUser) => {
    localStorage.setItem(TOKEN_KEY, newToken)
    localStorage.setItem(USER_KEY, JSON.stringify(newUser))
    setToken(newToken)
    setUser(newUser)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(TOKEN_KEY)
    localStorage.removeItem(USER_KEY)
    setToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    let active = true
    async function verifySession() {
      if (!token) {
        setLoading(false)
        return
      }
      try {
        const res = await api.get('/api/auth/me')
        if (!active) return
        const freshUser = {
          id: res.data.id,
          name: res.data.name,
          email: res.data.email,
          role: res.data.role,
        }
        setUser(freshUser)
        localStorage.setItem(USER_KEY, JSON.stringify(freshUser))
      } catch (err) {
        if (active && (err?.response?.status === 401 || err?.response?.status === 403)) {
          logout()
        }
      } finally {
        if (active) setLoading(false)
      }
    }
    verifySession()
    return () => {
      active = false
    }
  }, [token, logout])

  const login = useCallback(async (email, password) => {
    const res = await api.post('/api/auth/login', { email, password })
    persistSession(res.data.token, res.data.user)
    return res.data.user
  }, [persistSession])

  const signup = useCallback(async (name, email, password) => {
    const res = await api.post('/api/auth/signup', { name, email, password })
    persistSession(res.data.token, res.data.user)
    return res.data.user
  }, [persistSession])

  return (
    <AuthContext.Provider
      value={{
        token,
        user,
        loading,
        isAuthenticated: Boolean(token && user),
        isAdmin: user?.role === 'admin',
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}

