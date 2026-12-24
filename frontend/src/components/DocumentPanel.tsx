import { useRef, useState } from 'react'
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
}

function describe(doc: DocumentInfo): string {
  if (doc.processing_status === 'failed') return 'Could not be read. Remove it and try again.'
  if (doc.processing_status !== 'ready') return 'Reading and indexing…'
  return `${doc.total_pages} ${doc.total_pages === 1 ? 'page' : 'pages'}`
}

export function DocumentPanel(props: Props) {
  const { documents, loading, uploading, error, excluded, onToggle, onUpload, onRemove } = props
  const input = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)
  const [confirming, setConfirming] = useState<string | null>(null)

  const add = (list: FileList | null) => {
    if (list?.length) onUpload([...list])
  }

  return (
    <section
      aria-label="Documents"
      onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => { e.preventDefault(); setDragging(false); add(e.dataTransfer.files) }}
      className={`flex max-h-64 shrink-0 flex-col gap-4 overflow-y-auto border-b border-line p-4 lg:max-h-none lg:w-72 lg:border-r lg:border-b-0 ${dragging ? 'bg-marker' : 'bg-wash'}`}
    >
      <div className="flex items-center justify-between">
        <h2 className="font-semibold">Documents</h2>
        <button
          type="button"
          disabled={uploading}
          onClick={() => input.current?.click()}
          className="min-h-11 bg-ink px-4 text-sm font-medium text-white hover:bg-black disabled:opacity-50"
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
          onChange={(e) => { add(e.target.files); e.target.value = '' }}
        />
      </div>

      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      {loading && <p className="text-sm text-muted">Loading documents…</p>}
      {!loading && documents.length === 0 && !error && (
        <p className="text-sm text-muted">Add a PDF, or drop one here, to start asking questions.</p>
      )}

      <ul className="flex flex-col">
        {documents.map((doc) => (
          <li key={doc.doc_id} className="flex items-start gap-3 border-t border-line py-3">
            <input
              id={`use-${doc.doc_id}`}
              type="checkbox"
              checked={doc.processing_status === 'ready' && !excluded.has(doc.doc_id)}
              disabled={doc.processing_status !== 'ready'}
              onChange={() => onToggle(doc.doc_id)}
              className="mt-1 size-4 accent-ink"
            />
            <label htmlFor={`use-${doc.doc_id}`} className="min-w-0 flex-1 text-sm">
              <span className="block font-medium break-words">{doc.doc_name}</span>
              <span className={doc.processing_status === 'failed' ? 'text-red-700' : 'text-muted'}>{describe(doc)}</span>
            </label>
            <button
              type="button"
              aria-label={`${confirming === doc.doc_id ? 'Confirm removing' : 'Remove'} ${doc.doc_name}`}
              onBlur={() => setConfirming(null)}
              onClick={() => {
                if (confirming === doc.doc_id) onRemove(doc.doc_id)
                else setConfirming(doc.doc_id)
              }}
              className={`px-1 text-sm underline-offset-2 hover:underline ${confirming === doc.doc_id ? 'font-semibold text-red-700' : 'text-muted'}`}
            >
              {confirming === doc.doc_id ? 'Confirm' : 'Remove'}
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}
