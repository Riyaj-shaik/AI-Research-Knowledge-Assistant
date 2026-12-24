import { useEffect } from 'react'
import { pdfUrl } from '../api'
import { displayName } from '../names'
import type { Source } from '../types'

export function SourceViewer({ source, onClose }: { source: Source; onClose: () => void }) {
  const url = pdfUrl(source.doc_id, source.page_number)

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <aside
      aria-label="Source"
      className="fixed inset-0 z-10 flex animate-slide flex-col bg-sheet shadow-lift lg:static lg:w-[40%] lg:shrink-0"
    >
      <header className="flex min-h-16 items-center justify-between gap-4 px-5 pt-2">
        <h2 className="min-w-0">
          <span className="block truncate text-lg leading-tight font-bold">{displayName(source.doc_name)}</span>
          <span className="text-sm text-muted">Page {source.page_number}</span>
        </h2>
        <div className="flex shrink-0 gap-1 font-semibold">
          <a href={url} target="_blank" rel="noreferrer" className="flex min-h-11 items-center rounded-lg px-3 hover:bg-ink/10">
            New tab
          </a>
          <button type="button" onClick={onClose} className="min-h-11 rounded-lg px-3 hover:bg-ink/10">Close</button>
        </div>
      </header>
      <blockquote key={source.id} className="max-h-44 shrink-0 overflow-y-auto px-5 py-3 leading-relaxed">
        <mark className="animate-mark bg-transparent bg-linear-to-r from-marker to-marker bg-no-repeat box-decoration-clone px-1 text-[#14151a]">
          {source.text.replace(/^[.\s]+/, '')}
        </mark>
      </blockquote>
      {/* The key forces a reload: changing only #page=N does not move an open PDF. */}
      <iframe key={url} src={url} title={`${source.doc_name}, page ${source.page_number}`} className="min-h-0 flex-1" />
    </aside>
  )
}
