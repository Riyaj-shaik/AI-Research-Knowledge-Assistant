import { displayName } from '../names'
import type { Source } from '../types'

interface Props {
  sources: Source[]
  activeId: number | null
  onHover: (id: number | null) => void
  onOpenSource: (source: Source) => void
}

/** The passages the answer cites, as slips of paper torn from their pages. */
export function SourceCards({ sources, activeId, onHover, onOpenSource }: Props) {
  return (
    <ul aria-label="Sources used" className="-mx-2 mt-5 flex gap-3 overflow-x-auto px-2 pt-3 pb-5">
      {sources.map((source, i) => (
        <li key={source.id} className="shrink-0 animate-rise">
          <button
            type="button"
            onClick={() => onOpenSource(source)}
            onMouseEnter={() => onHover(source.id)}
            onMouseLeave={() => onHover(null)}
            aria-label={`Source ${source.id}, page ${source.page_number} of ${source.doc_name}`}
            className={`flex h-36 w-52 flex-col rounded-sm bg-sheet p-3 text-left transition ${
              activeId === source.id
                ? '-translate-y-2 shadow-lift ring-2 ring-marker'
                : `shadow-sheet ring-1 ring-line ${i % 2 ? 'rotate-1' : '-rotate-1'}`
            }`}
          >
            <span className="flex w-full items-center justify-between gap-2 text-sm font-semibold">
              <span className="rounded-sm bg-marker px-2 text-[#14151a]">{source.id}</span>
              <span className="text-muted">Page {source.page_number}</span>
            </span>
            <span className="mt-2 line-clamp-3 text-sm leading-snug">{source.text.replace(/^[.\s]+/, '')}</span>
            <span className="mt-auto w-full truncate text-sm text-muted">{displayName(source.doc_name)}</span>
          </button>
        </li>
      ))}
    </ul>
  )
}
