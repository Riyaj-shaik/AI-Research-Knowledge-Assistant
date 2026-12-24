import { useState } from 'react'
import type { Message, Source } from '../types'
import { Answer } from './Answer'
import { SourceCards } from './SourceCards'

/** One question with its answer and the passages it cites. */
export function Exchange({ message, onOpenSource }: { message: Message; onOpenSource: (source: Source) => void }) {
  const { question, answer, sources, status, error } = message
  const [activeId, setActiveId] = useState<number | null>(null)
  const [copied, setCopied] = useState(false)
  const cited = sources.filter((s) => answer.includes(`[${s.id}]`))

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(answer)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      // The browser refused clipboard access; the text can still be selected by hand.
    }
  }

  return (
    <li className="animate-rise py-8">
      <h2 className="mb-5 text-2xl leading-tight font-bold text-balance break-words text-pen lg:text-3xl">{question}</h2>

      {answer && (
        <Answer text={answer} sources={sources} activeId={activeId} onHover={setActiveId} onOpenSource={onOpenSource} />
      )}
      {status === 'streaming' && !answer && (
        <div role="status">
          <p className="mb-4 text-muted">Reading your documents…</p>
          {['w-full', 'w-11/12', 'w-3/5'].map((width, i) => (
            <div key={width} className={`mb-3 h-4 overflow-hidden rounded-sm bg-line/60 ${width}`}>
              <div className="h-full origin-left animate-scan bg-marker" style={{ animationDelay: `${i * 0.18}s` }} />
            </div>
          ))}
        </div>
      )}
      {status === 'streaming' && answer && <span className="mt-2 inline-block h-5 w-3 animate-caret bg-marker" />}
      {status === 'stopped' && <p className="mt-3 text-muted">Stopped.</p>}
      {status === 'error' && <p role="alert" className="mt-3 text-danger">{error}</p>}

      {cited.length > 0 && (
        <SourceCards sources={cited} activeId={activeId} onHover={setActiveId} onOpenSource={onOpenSource} />
      )}
      {status === 'done' && (
        <button type="button" onClick={() => void copy()} className="min-h-11 text-sm font-semibold text-muted hover:text-ink">
          {copied ? 'Copied' : 'Copy answer'}
        </button>
      )}
    </li>
  )
}
