import { useEffect, useRef, useState } from 'react'
import type { Message, Source } from '../types'
import { Answer } from './Answer'

interface Props {
  messages: Message[]
  streaming: boolean
  /** How many documents will be searched. */
  activeCount: number
  onAsk: (question: string) => void
  onStop: () => void
  onReset: () => void
  onOpenSource: (source: Source) => void
}

export function Chat({ messages, streaming, activeCount, onAsk, onStop, onReset, onOpenSource }: Props) {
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
      <header className="flex min-h-16 items-center justify-between gap-4 border-b border-line px-4 lg:px-8">
        <h1 className="text-lg font-semibold">Research Assistant</h1>
        {messages.length > 0 && (
          <button type="button" onClick={onReset} className="min-h-11 text-sm underline underline-offset-4">
            New chat
          </button>
        )}
      </header>

      <div className="flex-1 overflow-y-auto px-4 lg:px-8">
        {messages.length === 0 ? (
          <div className="mx-auto max-w-2xl py-16">
            <p className="text-3xl leading-tight font-semibold text-balance">
              Ask your documents. <span className="bg-marker px-1">Check the page.</span>
            </p>
            <p className="mt-4 max-w-prose text-muted">
              Answers come only from the PDFs you add. Select a highlighted number to open the page it came from.
            </p>
          </div>
        ) : (
          <ol className="mx-auto max-w-2xl">
            {messages.map((m) => (
              <li key={m.id} className="border-b border-line py-8 last:border-0">
                <h2 className="mb-4 text-xl font-semibold break-words">{m.question}</h2>
                {m.answer && <Answer text={m.answer} sources={m.sources} onOpenSource={onOpenSource} />}
                {m.status === 'streaming' && !m.answer && <p className="text-muted">Searching your documents…</p>}
                {m.status === 'stopped' && <p className="mt-3 text-sm text-muted">Stopped.</p>}
                {m.status === 'error' && <p role="alert" className="mt-3 text-sm text-red-700">{m.error}</p>}
              </li>
            ))}
          </ol>
        )}
        <div ref={end} />
      </div>

      <form
        onSubmit={(e) => { e.preventDefault(); submit() }}
        className="border-t border-line px-4 py-4 lg:px-8"
      >
        <div className="mx-auto flex max-w-2xl items-end gap-3">
          <textarea
            aria-label="Your question"
            rows={2}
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
            className="min-w-0 flex-1 resize-none border border-line bg-white p-3 focus:border-ink"
          />
          {streaming ? (
            <button type="button" onClick={onStop} className="min-h-11 border border-ink px-5 font-medium">Stop</button>
          ) : (
            <button type="submit" disabled={!canAsk} className="min-h-11 bg-ink px-5 font-medium text-white disabled:opacity-40">
              Ask
            </button>
          )}
        </div>
      </form>
    </main>
  )
}
