import { createContext, useContext, type ComponentProps } from 'react'
import Markdown from 'react-markdown'
import type { Source } from '../types'

interface CitationState {
  sources: Source[]
  activeId: number | null
  onHover: (id: number | null) => void
  onOpenSource: (source: Source) => void
}

const CitationContext = createContext<CitationState | null>(null)

/** Turn [2] into a markdown link, but only when source 2 exists. */
function linkCitations(text: string, sources: Source[]): string {
  return text.replace(/\[(\d+)\](?!\()/g, (match, id) =>
    sources.some((s) => s.id === Number(id)) ? `[${id}](#source-${id})` : match,
  )
}

function CitationLink({ href, children }: ComponentProps<'a'>) {
  const state = useContext(CitationContext)
  const source = state?.sources.find((s) => href === `#source-${s.id}`)
  if (!state || !source) {
    return <a href={href} target="_blank" rel="noreferrer" className="text-pen underline">{children}</a>
  }
  const { activeId, onHover, onOpenSource } = state
  return (
    <button
      type="button"
      onClick={() => onOpenSource(source)}
      onMouseEnter={() => onHover(source.id)}
      onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(source.id)}
      onBlur={() => onHover(null)}
      aria-label={`Open source ${source.id}: ${source.doc_name}, page ${source.page_number}`}
      className={`mx-0.5 min-w-7 animate-mark rounded-sm bg-linear-to-r from-marker to-marker bg-no-repeat px-2 text-base font-bold text-[#14151a] transition-transform ${activeId === source.id ? 'scale-125' : '-rotate-2'}`}
    >
      {children}
    </button>
  )
}

// Must stay outside the component. A new function here on every render would make React
// replace the citation buttons on hover, and a click in progress would be lost.
const components = { a: CitationLink }

export function Answer({ text, ...state }: CitationState & { text: string }) {
  return (
    <CitationContext value={state}>
      <div className="answer text-lg leading-relaxed break-words">
        <Markdown components={components}>{linkCitations(text, state.sources)}</Markdown>
      </div>
    </CitationContext>
  )
}
