import { useRef, useState } from 'react'
import { askQuestion, clearSession } from '../api'
import type { Message } from '../types'

export function useChat() {
  const [messages, setMessages] = useState<Message[]>([])
  const [sessionId, setSessionId] = useState(() => crypto.randomUUID())
  const controller = useRef<AbortController | null>(null)

  const streaming = messages.at(-1)?.status === 'streaming'

  const ask = async (question: string, docIds: string[]) => {
    const id = crypto.randomUUID()
    const update = (change: (m: Message) => Partial<Message>) =>
      setMessages((all) => all.map((m) => (m.id === id ? { ...m, ...change(m) } : m)))

    setMessages((all) => [...all, { id, question, answer: '', sources: [], status: 'streaming' }])
    const abort = new AbortController()
    controller.current = abort

    try {
      let finished = false
      for await (const event of askQuestion(question, docIds, sessionId, abort.signal)) {
        if (event.type === 'sources') update(() => ({ sources: event.data }))
        else if (event.type === 'token') update((m) => ({ answer: m.answer + event.data }))
        else if (event.type === 'error') throw new Error(event.data)
        else finished = true
      }
      if (!finished) throw new Error('The connection closed before the answer was complete.')
      update(() => ({ status: 'done' }))
    } catch (e) {
      if (abort.signal.aborted) update(() => ({ status: 'stopped' }))
      else update(() => ({ status: 'error', error: e instanceof Error ? e.message : 'Something went wrong.' }))
    }
  }

  const stop = () => controller.current?.abort()

  const reset = () => {
    stop()
    // The new chat uses a new session id, so a failed cleanup does not affect it.
    clearSession(sessionId).catch(() => {})
    setSessionId(crypto.randomUUID())
    setMessages([])
  }

  return { messages, streaming, ask, stop, reset }
}
