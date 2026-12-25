import { useState, type FormEvent } from 'react'
import { logIn, register, startDemo } from '../api'
import type { User } from '../types'
import { HeroArt } from './HeroArt'
import { ThemeToggle } from './ThemeToggle'

const field = 'mt-1 min-h-12 w-full rounded-xl bg-sheet px-4 text-lg ring-1 ring-line outline-none focus:ring-2 focus:ring-pen'

export function Login({ onLogin, notice }: { onLogin: (user: User) => void; notice: string | null }) {
  const [creating, setCreating] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(notice)

  const run = async (action: () => Promise<User>) => {
    setBusy(true)
    setError(null)
    try {
      onLogin(await action())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
      setBusy(false)
    }
  }

  const submit = (e: FormEvent) => {
    e.preventDefault()
    void run(() => (creating ? register : logIn)(email.trim(), password))
  }

  return (
    <div className="flex min-h-full flex-col lg:flex-row">
      <section className="flex flex-col justify-between gap-10 bg-shelf p-6 lg:w-1/2 lg:p-12">
        <p className="text-xl font-bold tracking-tight">Research Assistant</p>
        <div className="mx-auto hidden w-full max-w-md lg:block"><HeroArt /></div>
        <h1 className="max-w-xl text-4xl leading-[1.02] font-bold tracking-tight text-balance lg:text-6xl">
          Ask your PDFs. Every answer shows its page.
        </h1>
      </section>

      <main className="flex flex-1 flex-col p-6 lg:p-12">
        <div className="self-end"><ThemeToggle /></div>
        <div className="m-auto w-full max-w-sm">
          <button
            type="button"
            disabled={busy}
            onClick={() => void run(startDemo)}
            className="min-h-14 w-full rounded-xl bg-marker px-5 text-lg font-bold text-[#14151a] transition active:scale-[0.98] disabled:opacity-60"
          >
            Try the demo
          </button>
          <p className="mt-3 text-muted">No account needed. It opens with a sample PDF and is deleted after a day.</p>

          <form onSubmit={submit} className="mt-10 flex flex-col gap-4">
            <h2 className="text-2xl font-bold">{creating ? 'Create an account' : 'Log in'}</h2>
            <label className="font-semibold">
              Email
              <input type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} className={field} />
            </label>
            <label className="font-semibold">
              Password
              <input
                type="password"
                required
                minLength={8}
                autoComplete={creating ? 'new-password' : 'current-password'}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className={field}
              />
              {creating && <span className="mt-1 block text-sm font-normal text-muted">At least 8 characters.</span>}
            </label>
            {error && <p role="alert" className="text-danger">{error}</p>}
            <button type="submit" disabled={busy} className="min-h-12 rounded-xl bg-ink px-5 font-bold text-paper transition active:scale-[0.98] disabled:opacity-60">
              {creating ? 'Create account' : 'Log in'}
            </button>
          </form>
          <button type="button" onClick={() => { setCreating(!creating); setError(null) }} className="mt-3 min-h-11 font-semibold text-pen hover:underline">
            {creating ? 'I already have an account' : 'Create an account'}
          </button>
        </div>
      </main>
    </div>
  )
}
