import type { AnswerEvent, DocumentInfo } from './types'

const BASE = import.meta.env.VITE_API_URL ?? '/api'

async function request(path: string, init?: RequestInit): Promise<Response> {
  let response: Response
  try {
    response = await fetch(BASE + path, init)
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    throw new Error('Cannot reach the server. Check that the API is running.')
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null)
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status}).`)
  }
  return response
}

export async function listDocuments(): Promise<DocumentInfo[]> {
  const body = await (await request('/documents/')).json()
  return body.documents
}

export async function uploadDocument(file: File): Promise<void> {
  const form = new FormData()
  form.append('file', file)
  await request('/documents/upload', { method: 'POST', body: form })
}

export async function deleteDocument(docId: string): Promise<void> {
  await request(`/documents/${docId}`, { method: 'DELETE' })
}

export async function clearSession(sessionId: string): Promise<void> {
  await request(`/assistant/session/${sessionId}`, { method: 'DELETE' })
}

export function pdfUrl(docId: string, page: number): string {
  return `${BASE}/documents/${docId}/file#page=${page}`
}

/**
 * Read Server-Sent Events from a response body.
 * A network chunk can end in the middle of an event (or a character), so text is
 * buffered until the blank line that ends each event.
 */
export async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<AnswerEvent> {
  const reader = body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  try {
    while (true) {
      const { value, done } = await reader.read()
      if (done) return
      buffer += decoder.decode(value, { stream: true })
      let end: number
      while ((end = buffer.indexOf('\n\n')) !== -1) {
        const lines = buffer.slice(0, end).split('\n')
        buffer = buffer.slice(end + 2)
        const type = lines.find((line) => line.startsWith('event: '))?.slice(7)
        const data = lines.find((line) => line.startsWith('data: '))?.slice(6)
        if (type && data) yield { type, data: JSON.parse(data) } as AnswerEvent
      }
    }
  } finally {
    reader.releaseLock()
  }
}

export async function* askQuestion(
  question: string,
  docIds: string[],
  sessionId: string,
  signal: AbortSignal,
): AsyncGenerator<AnswerEvent> {
  // EventSource only supports GET, so the stream is read from a normal POST request.
  const response = await request('/assistant/ask/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question, doc_ids: docIds, session_id: sessionId }),
    signal,
  })
  if (!response.body) throw new Error('The server sent an empty response.')
  yield* readEvents(response.body)
}
