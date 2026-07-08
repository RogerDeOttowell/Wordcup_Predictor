import { useState, useCallback } from 'react'

const STORAGE_KEY = 'wc_admin_api_key'

export function useAuth() {
  const [apiKey, setApiKeyState] = useState<string>(
    () => localStorage.getItem(STORAGE_KEY) || ''
  )

  const isAdmin = !!apiKey

  const login = useCallback((key: string) => {
    localStorage.setItem(STORAGE_KEY, key)
    setApiKeyState(key)
  }, [])

  const logout = useCallback(() => {
    localStorage.removeItem(STORAGE_KEY)
    setApiKeyState('')
  }, [])

  return { apiKey, isAdmin, login, logout }
}
