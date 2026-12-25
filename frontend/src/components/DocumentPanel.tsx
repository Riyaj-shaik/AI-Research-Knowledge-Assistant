import { useRef, useState } from 'react'
import { displayName } from '../names'
import type { DocumentInfo } from '../types'

interface Props {
  documents: DocumentInfo[]
  loading: boolean
  uploading: boolean
  error: string | null
  excluded: Set<string>
  onToggle: (docId: string) => void
  onUpload: (files: File[]) => void
  onRemove: (docId: string) => void
  onRetry: (docId: string) => void
}

function describe(doc: DocumentInfo): string {
  if (doc.processing_status === 'failed') return 'Processing failed'
  if (doc.processing_status !== 'ready') return 'Reading…'
  return `${doc.total_pages} ${doc.total_pages === 1 ? 'page' : 'pages'}`
}

export function DocumentPanel(props: Props) {
  const { documents, loading, uploading, error, excluded, onToggle, onUpload, onRemove, onRetry } = props
  const input = useRef<HTMLInputElement>(null)
  const [confirming, setConfirming] = useState<string | null>(null)

  return (
    <section aria-label="Documents" className="flex shrink-0 flex-col gap-4 bg-shelf p-4 lg:w-80 lg:overflow-y-auto lg:p-6">
      <div className="flex items-center justify-between gap-4 lg:flex-col lg:items-stretch lg:gap-6">
        <h1 className="text-xl leading-none font-bold tracking-tight lg:text-3xl">Research Assistant</h1>
        <button
          type="button"
          disabled={uploading}
          onClick={() => input.current?.click()}
          className="min-h-12 shrink-0 rounded-xl bg-ink px-5 font-bold text-paper transition hover:opacity-90 active:scale-[0.98] disabled:opacity-60"
        >
          {uploading ? 'Uploading…' : 'Add PDF'}
        </button>
        <input
          ref={input}
          type="file"
          accept="application/pdf,.pdf"
          multiple
          hidden
          aria-label="Choose PDF files"
          onChange={(e) => { if (e.target.files?.length) onUpload([...e.target.files]); e.target.value = '' }}
        />
      </div>

      {error && <p role="alert" className="font-semibold text-danger">{error}</p>}
      {loading && <p className="text-shelf-muted">Loading documents…</p>}
      {!loading && documents.length === 0 && !error && (
        <p className="text-shelf-muted">Your documents will be stacked here.</p>
      )}

      {documents.length > 0 && (
        <ul className="-mx-4 flex gap-3 overflow-x-auto px-4 pb-2 lg:mx-0 lg:flex-col lg:overflow-visible lg:px-0">
          {documents.map((doc) => {
            const ready = doc.processing_status === 'ready'
            const failed = doc.processing_status === 'failed'
            const selected = ready && !excluded.has(doc.doc_id)
            return (
              <li
                key={doc.doc_id}
                className={`relative w-64 shrink-0 animate-rise overflow-hidden rounded-sm bg-sheet p-3 transition lg:w-auto ${
                  selected || !ready ? 'shadow-sheet' : 'opacity-60'
                }`}
              >
                <div className="flex gap-3">
                  <input
                    id={`use-${doc.doc_id}`}
                    type="checkbox"
                    aria-label={`Search ${doc.doc_name}`}
                    checked={selected}
                    disabled={!ready}
                    onChange={() => onToggle(doc.doc_id)}
                    className="mt-0.5 size-5 shrink-0 accent-pen"
                  />
                  <label htmlFor={`use-${doc.doc_id}`} title={doc.doc_name} className="line-clamp-2 min-w-0 flex-1 leading-snug font-semibold break-words">
                    {displayName(doc.doc_name)}
                  </label>
                </div>
                <div className="mt-1 flex items-center justify-between gap-2 pl-8 text-sm">
                  <span className={failed ? 'text-danger' : 'text-muted'}>{describe(doc)}</span>
                  {failed && (
                    <button
                      type="button"
                      aria-label={`Try again with ${doc.doc_name}`}
                      onClick={() => onRetry(doc.doc_id)}
                      className="-m-2 ml-auto p-2 font-bold hover:underline"
                    >
                      Try again
                    </button>
                  )}
                  <button
                    type="button"
                    aria-label={`${confirming === doc.doc_id ? 'Confirm removing' : 'Remove'} ${doc.doc_name}`}
                    onBlur={() => setConfirming(null)}
                    onClick={() => {
                      if (confirming === doc.doc_id) onRemove(doc.doc_id)
                      else setConfirming(doc.doc_id)
                    }}
                    className={`-m-2 p-2 hover:underline ${confirming === doc.doc_id ? 'font-bold text-danger' : 'text-muted'}`}
                  >
                    {confirming === doc.doc_id ? 'Confirm' : 'Remove'}
                  </button>
                </div>
                {!ready && !failed && <div className="absolute inset-x-0 bottom-0 h-1.5 origin-left animate-scan bg-pen" />}
              </li>
            )
          })}
        </ul>
      )}
    </section>
  )
}
