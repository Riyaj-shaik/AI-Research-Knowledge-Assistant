import { Login } from './components/Login'
import { Workspace } from './components/Workspace'
import { useAuth } from './hooks/useAuth'

export default function App() {
  const { user, setUser, leave, error } = useAuth()
  if (user === undefined) return null
  if (user === null) return <Login onLogin={setUser} notice={error} />
  // The key gives each user a fresh workspace, so nothing is left from the previous one.
  return <Workspace key={user.id} user={user} onLogOut={leave} notice={error} />
}
