import type { AnswerEvent, DocumentInfo, Turn, User } from './types'

// The web app and the API share one address, so the browser sends the login cookie by itself.
const BASE = '/api'

export const LOGGED_OUT = 'logged-out'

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
    if (response.status === 401 && !path.startsWith('/auth/')) window.dispatchEvent(new Event(LOGGED_OUT))
    // FastAPI sends a list when a field is invalid.
    if (response.status === 422 && path.startsWith('/auth/')) throw new Error('Check the email address and password, then try again.')
    throw new Error(typeof body?.detail === 'string' ? body.detail : `Request failed (${response.status}).`)
  }
  return response
}

const postJson = (path: string, body: object) =>
  request(path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })

export async function currentUser(): Promise<User | null> {
  const response = await fetch(`${BASE}/auth/me`).catch(() => null)
  if (response?.status === 401) return null
  if (!response?.ok) throw new Error('Cannot reach the server. Check that the API is running.')
  return response.json()
}

export const logIn = async (email: string, password: string): Promise<User> =>
  (await postJson('/auth/login', { email, password })).json()

export const register = async (email: string, password: string): Promise<User> =>
  (await postJson('/auth/register', { email, password })).json()

export const startDemo = async (): Promise<User> => (await request('/auth/demo', { method: 'POST' })).json()

export async function logOut(): Promise<void> {
  await request('/auth/logout', { method: 'POST' })
}

export async function loadHistory(sessionId: string): Promise<Turn[]> {
  return (await (await request(`/assistant/session/${sessionId}`)).json()).history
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

export async function retryDocument(docId: string): Promise<void> {
  await request(`/documents/${docId}/reprocess`, { method: 'POST' })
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
