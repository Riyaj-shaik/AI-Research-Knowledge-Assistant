import { pdfUrl } from '../api'
import type { Source } from '../types'

export function SourceViewer({ source, onClose }: { source: Source; onClose: () => void }) {
  const url = pdfUrl(source.doc_id, source.page_number)
  return (
    <aside
      aria-label="Source"
      className="fixed inset-0 z-10 flex flex-col bg-white lg:static lg:w-[42%] lg:shrink-0 lg:border-l lg:border-line"
    >
      <header className="flex min-h-16 items-center justify-between gap-4 border-b border-line px-4">
        <h2 className="min-w-0 text-sm">
          <span className="block truncate font-semibold">{source.doc_name}</span>
          <span className="text-muted">Page {source.page_number}</span>
        </h2>
        <div className="flex shrink-0 gap-4 text-sm">
          <a href={url} target="_blank" rel="noreferrer" className="flex min-h-11 items-center underline underline-offset-4">
            Open in new tab
          </a>
          <button type="button" onClick={onClose} className="min-h-11 underline underline-offset-4">Close</button>
        </div>
      </header>
      <blockquote className="max-h-48 shrink-0 overflow-y-auto border-b border-line p-4 text-sm leading-relaxed">
        <mark className="bg-marker box-decoration-clone">{source.text}</mark>
      </blockquote>
      {/* The key forces a reload: changing only #page=N does not move an open PDF. */}
      <iframe key={url} src={url} title={`${source.doc_name}, page ${source.page_number}`} className="min-h-0 flex-1" />
    </aside>
  )
}
