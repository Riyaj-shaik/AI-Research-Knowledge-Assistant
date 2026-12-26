import { useCallback, useEffect, useState } from 'react'
import { currentUser, logOut, LOGGED_OUT } from '../api'
import type { User } from '../types'

/** undefined while checking, null when nobody is logged in. */
export function useAuth() {
  const [user, setUser] = useState<User | null | undefined>(undefined)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    currentUser()
      .then(setUser)
      .catch((e: Error) => { setError(e.message); setUser(null) })
    // Sent by api.ts when the server says that the login has expired.
    const onLoggedOut = () => { setError(null); setUser(null) }
    window.addEventListener(LOGGED_OUT, onLoggedOut)
    return () => window.removeEventListener(LOGGED_OUT, onLoggedOut)
  }, [])

  const leave = useCallback(() => {
    setError(null)
    logOut().then(() => setUser(null)).catch((e: Error) => setError(`You are still logged in. ${e.message}`))
  }, [])

  return { user, setUser, leave, error }
}
