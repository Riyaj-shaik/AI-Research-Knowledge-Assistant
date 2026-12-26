import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, expect, test, vi } from 'vitest'
import App from './App'

const doc = { doc_id: 'd1', doc_name: 'lease.pdf', total_pages: 4, processing_status: 'ready' }
const user = { id: 7, email: 'riya@example.com', is_demo: false }
const source = { id: 1, doc_id: 'd1', doc_name: 'lease.pdf', page_number: 3, text: 'Notice is 30 days.' }
const sse = (events: [string, unknown][]) =>
  events.map(([type, data]) => `event: ${type}\ndata: ${JSON.stringify(data)}\n\n`).join('')

function mockApi(documents: object[], stream = '', history: object[] = []) {
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) => {
    if (url.endsWith('/auth/me')) return Response.json(user)
    if (url.includes('/assistant/session/')) return Response.json({ history })
    return url.endsWith('/ask/stream') ? new Response(stream) : Response.json({ documents })
  })
  vi.stubGlobal('fetch', fetchMock)
  return fetchMock
}
afterEach(() => { vi.unstubAllGlobals(); localStorage.clear() })

async function ask(question: string) {
  await screen.findByText('4 pages')
  await userEvent.type(screen.getByLabelText('Your question'), `${question}{Enter}`)
}

test('shows the answer and opens the cited page', async () => {
  const api = mockApi([doc], sse([['sources', [source]], ['token', 'It is 30 days '], ['token', '[1]. See [9].'], ['done', {}]]))
  render(<App />)
  await ask('Notice period?')

  await userEvent.click(await screen.findByRole('button', { name: 'Open source 1: lease.pdf, page 3' }))
  expect(document.querySelector('iframe')).toHaveAttribute('src', '/api/documents/d1/file#page=3')
  // Source 9 was never sent, so it must stay plain text.
  expect(screen.getByText(/See \[9\]/)).toBeInTheDocument()

  const body = JSON.parse(api.mock.calls.find(([url]) => url.endsWith('/ask/stream'))![1]!.body as string)
  expect(body).toMatchObject({ question: 'Notice period?', doc_ids: ['d1'] })
})

test('keeps the partial answer and shows the error when generation fails', async () => {
  mockApi([doc], sse([['sources', [source]], ['token', 'It is'], ['error', 'Please try again.']]))
  render(<App />)
  await ask('Notice period?')
  expect(await screen.findByRole('alert')).toHaveTextContent('Please try again.')
  expect(screen.getByText('It is')).toBeInTheDocument()
})

test('reports a connection that closes early', async () => {
  mockApi([doc], sse([['sources', [source]], ['token', 'It is']]))
  render(<App />)
  await ask('Notice period?')
  expect(await screen.findByRole('alert')).toHaveTextContent('closed before the answer was complete')
})

test('cannot ask when no document is selected', async () => {
  mockApi([doc])
  render(<App />)
  await userEvent.click(await screen.findByRole('checkbox', { name: /lease.pdf/ }))
  await userEvent.type(screen.getByLabelText('Your question'), 'Hello')
  expect(screen.getByRole('button', { name: 'Ask' })).toBeDisabled()
})

test('removing a document needs a second click', async () => {
  const api = mockApi([doc])
  render(<App />)
  const deletes = () => api.mock.calls.filter(([, init]) => init?.method === 'DELETE').length
  await userEvent.click(await screen.findByRole('button', { name: 'Remove lease.pdf' }))
  expect(deletes()).toBe(0)
  await userEvent.click(screen.getByRole('button', { name: 'Confirm removing lease.pdf' }))
  expect(deletes()).toBe(1)
})

test('a suggestion asks its question, and only cited passages become cards', async () => {
  const unused = { ...source, id: 2, page_number: 4 }
  mockApi([doc], sse([['sources', [source, unused]], ['token', 'Thirty days [1].'], ['done', {}]]))
  render(<App />)
  await userEvent.click(await screen.findByRole('button', { name: /Summarise this/ }))
  expect(await screen.findByRole('button', { name: 'Source 1, page 3 of lease.pdf' })).toBeInTheDocument()
  expect(screen.queryByRole('button', { name: /^Source 2/ })).not.toBeInTheDocument()
})

test('uploads a PDF dropped anywhere on the page', async () => {
  const api = mockApi([doc])
  render(<App />)
  await screen.findByText('4 pages')
  const dataTransfer = { types: ['Files'], files: [new File(['%PDF'], 'new.pdf', { type: 'application/pdf' })] }
  fireEvent.dragEnter(window, { dataTransfer })
  expect(screen.getByText('Drop your PDF')).toBeInTheDocument()
  fireEvent.drop(window, { dataTransfer })
  expect(screen.queryByText('Drop your PDF')).not.toBeInTheDocument()
  await waitFor(() => expect(api.mock.calls.some(([url]) => url.endsWith('/documents/upload'))).toBe(true))
})

test('shows the login screen, explains a wrong password, then opens the workspace', async () => {
  let attempts = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url.endsWith('/auth/me')) return Response.json({}, { status: 401 })
    if (url.endsWith('/auth/login')) {
      attempts += 1
      return attempts === 1 ? Response.json({ detail: 'Wrong email or password.' }, { status: 401 }) : Response.json(user)
    }
    return Response.json({ documents: [doc], history: [] })
  }))
  render(<App />)
  await userEvent.type(await screen.findByLabelText('Email'), 'riya@example.com')
  await userEvent.type(screen.getByLabelText('Password'), 'correct horse')
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('Wrong email or password.')
  await userEvent.click(screen.getByRole('button', { name: 'Log in' }))
  expect(await screen.findByText('4 pages')).toBeInTheDocument()
})

test('brings back the saved chat with working citations', async () => {
  mockApi([doc], '', [
    { role: 'user', content: 'Notice period?', sources: [] },
    { role: 'assistant', content: 'It is 30 days [1].', sources: [source] },
  ])
  render(<App />)
  expect(await screen.findByRole('heading', { name: 'Notice period?' })).toBeInTheDocument()
  expect(screen.getByRole('button', { name: /^Open source 1/ })).toBeInTheDocument()
})

test('returns to the login screen when the login has expired', async () => {
  vi.stubGlobal('fetch', vi.fn(async (url: string) =>
    url.endsWith('/auth/me') ? Response.json(user) : Response.json({ detail: 'Please log in.' }, { status: 401 }),
  ))
  render(<App />)
  expect(await screen.findByRole('button', { name: 'Try the demo' })).toBeInTheDocument()
})

test('a failed document can be tried again without uploading it', async () => {
  const api = mockApi([{ ...doc, processing_status: 'failed' }])
  render(<App />)
  await userEvent.click(await screen.findByRole('button', { name: 'Try again with lease.pdf' }))
  expect(api.mock.calls.some(([url, init]) => url === '/api/documents/d1/reprocess' && init?.method === 'POST')).toBe(true)
})

test('says so when logging out fails, and logs out on the next try', async () => {
  let attempts = 0
  vi.stubGlobal('fetch', vi.fn(async (url: string) => {
    if (url.endsWith('/auth/me')) return Response.json(user)
    if (url.endsWith('/auth/logout') && ++attempts === 1) throw new TypeError('Failed to fetch')
    return Response.json({ documents: [doc], history: [] })
  }))
  render(<App />)
  await userEvent.click(await screen.findByRole('button', { name: 'Log out' }))
  expect(await screen.findByRole('alert')).toHaveTextContent('You are still logged in.')
  await userEvent.click(screen.getByRole('button', { name: 'Log out' }))
  expect(await screen.findByRole('button', { name: 'Try the demo' })).toBeInTheDocument()
  expect(screen.queryByText(/still logged in/)).not.toBeInTheDocument()
})
