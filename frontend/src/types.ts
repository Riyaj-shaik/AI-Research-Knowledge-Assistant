export type ProcessingStatus = 'pending' | 'processing' | 'ready' | 'failed'

export interface DocumentInfo {
  doc_id: string
  doc_name: string
  total_pages: number
  processing_status: ProcessingStatus
}

/** A numbered passage the answer can cite as [id]. */
export interface Source {
  id: number
  doc_id: string
  doc_name: string
  page_number: number
  text: string
}

export interface Message {
  id: string
  question: string
  answer: string
  sources: Source[]
  status: 'streaming' | 'done' | 'stopped' | 'error'
  error?: string
}

/** Events sent by POST /assistant/ask/stream. */
export type AnswerEvent =
  | { type: 'sources'; data: Source[] }
  | { type: 'token'; data: string }
  | { type: 'done'; data: { session_id: string } }
  | { type: 'error'; data: string }
