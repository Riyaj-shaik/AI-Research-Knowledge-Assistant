import { useEffect, useRef, useState } from 'react'
import type { Message, Source } from '../types'
import { Exchange } from './Exchange'
import { ThemeToggle } from './ThemeToggle'
import { Welcome } from './Welcome'

interface Props {
  messages: Message[]
  streaming: boolean
  account: string
  onLogOut: () => void
  /** Shown when logging out fails. */
  notice: string | null
  /** How many documents will be searched. */
  activeCount: number
  onAsk: (question: string) => void
  onStop: () => void
  onReset: () => void
  onOpenSource: (source: Source) => void
}

export function Chat({ messages, streaming, account, onLogOut, notice, activeCount, onAsk, onStop, onReset, onOpenSource }: Props) {
  const [draft, setDraft] = useState('')
  const end = useRef<HTMLDivElement>(null)
  const canAsk = activeCount > 0 && !streaming && draft.trim() !== ''

  // Follow new questions, but leave the scroll position alone while an answer streams in.
  useEffect(() => {
    if (messages.length) end.current?.scrollIntoView({ block: 'end' })
  }, [messages.length])

  const submit = () => {
    if (!canAsk) return
    onAsk(draft.trim())
    setDraft('')
  }

  return (
    <main className="flex min-h-0 min-w-0 flex-1 flex-col">
      <header className="flex min-h-16 items-center justify-end gap-2 px-4 lg:px-8">
        {messages.length > 0 && (
          <button type="button" onClick={onReset} className="min-h-11 rounded-lg px-3 font-semibold hover:bg-ink/10">
            New chat
          </button>
        )}
        <ThemeToggle />
        <span className="hidden max-w-48 truncate text-muted sm:block" title={account}>{account}</span>
        <button type="button" onClick={onLogOut} className="min-h-11 rounded-lg px-3 font-semibold hover:bg-ink/10">
          Log out
        </button>
      </header>
      {notice && <p role="alert" className="px-4 text-right font-semibold text-danger lg:px-8">{notice}</p>}

      <div className="flex-1 overflow-x-clip overflow-y-auto px-4 lg:px-10">
        {messages.length === 0 ? (
          <Welcome ready={activeCount > 0} onAsk={onAsk} />
        ) : (
          <ol className="mx-auto max-w-2xl divide-y divide-line">
            {messages.map((m) => <Exchange key={m.id} message={m} onOpenSource={onOpenSource} />)}
          </ol>
        )}
        <div ref={end} />
      </div>

      <form onSubmit={(e) => { e.preventDefault(); submit() }} className="px-4 pt-2 pb-5 lg:px-10">
        <div className="mx-auto flex max-w-2xl items-end gap-2 rounded-2xl bg-sheet p-2 shadow-lift ring-1 ring-line focus-within:ring-2 focus-within:ring-pen">
          <textarea
            aria-label="Your question"
            rows={1}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault()
                submit()
              }
            }}
            placeholder={
              activeCount
                ? `Ask about ${activeCount} ${activeCount === 1 ? 'document' : 'documents'}`
                : 'Add or select a document first'
            }
            className="field-sizing-content max-h-40 min-h-12 min-w-0 flex-1 resize-none bg-transparent px-3 py-2.5 text-lg outline-none placeholder:text-muted"
          />
          {streaming ? (
            <button type="button" onClick={onStop} className="min-h-12 rounded-xl px-5 font-bold ring-2 ring-ink ring-inset">Stop</button>
          ) : (
            <button
              type="submit"
              disabled={!canAsk}
              className="min-h-12 rounded-xl bg-marker px-6 font-bold text-[#14151a] transition active:scale-95 disabled:bg-line disabled:text-muted"
            >
              Ask
            </button>
          )}
        </div>
      </form>
    </main>
  )
}
