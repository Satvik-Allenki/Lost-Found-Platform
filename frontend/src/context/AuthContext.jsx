import { createContext, useCallback, useEffect, useState } from 'react'
import { authService } from '../services/authService'

export const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [token, setToken] = useState(() => localStorage.getItem('lfd_token'))
  const [loading, setLoading] = useState(true)

  const clearSession = useCallback(() => {
    localStorage.removeItem('lfd_token')
    setToken(null)
    setUser(null)
  }, [])

  useEffect(() => {
    let active = true
    async function hydrateUser() {
      if (!token) {
        if (active) setLoading(false)
        return
      }
      try {
        const profile = await authService.getMe()
        if (active) setUser(profile)
      } catch {
        if (active) clearSession()
      } finally {
        if (active) setLoading(false)
      }
    }
    hydrateUser()
    return () => {
      active = false
    }
  }, [token, clearSession])

  const login = async (credentials) => {
    const data = await authService.login(credentials)
    localStorage.setItem('lfd_token', data.access_token)
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }

  const register = async (payload) => {
    const data = await authService.register(payload)
    localStorage.setItem('lfd_token', data.access_token)
    setToken(data.access_token)
    setUser(data.user)
    return data.user
  }

  const logout = () => {
    clearSession()
  }

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

