import Markdown from 'react-markdown'
import type { Source } from '../types'

interface Props {
  text: string
  sources: Source[]
  onOpenSource: (source: Source) => void
}

/** Turn [2] into a markdown link, but only when source 2 exists. */
function linkCitations(text: string, sources: Source[]): string {
  return text.replace(/\[(\d+)\](?!\()/g, (match, id) =>
    sources.some((s) => s.id === Number(id)) ? `[${id}](#source-${id})` : match,
  )
}

export function Answer({ text, sources, onOpenSource }: Props) {
  return (
    <div className="answer leading-relaxed break-words">
      <Markdown
        components={{
          a({ href, children }) {
            const source = sources.find((s) => href === `#source-${s.id}`)
            if (!source) {
              return <a href={href} target="_blank" rel="noreferrer" className="underline">{children}</a>
            }
            return (
              <button
                type="button"
                onClick={() => onOpenSource(source)}
                title={`${source.doc_name}, page ${source.page_number}`}
                aria-label={`Open source ${source.id}: ${source.doc_name}, page ${source.page_number}`}
                className="mx-0.5 min-w-6 bg-marker px-1.5 text-sm font-semibold hover:bg-ink hover:text-white"
              >
                {children}
              </button>
            )
          },
        }}
      >
        {linkCitations(text, sources)}
      </Markdown>
    </div>
  )
}
