import { useEffect, useRef, useState } from 'react'
import { askQuestion, clearSession, loadHistory } from '../api'
import type { Message, Turn } from '../types'

/** The server saves a question and its answer as two turns, always together. */
function toMessages(history: Turn[]): Message[] {
  return history.flatMap((turn, i) =>
    turn.role === 'assistant' && i > 0
      ? [{ id: `saved-${i}`, question: history[i - 1].content, answer: turn.content, sources: turn.sources, status: 'done' as const }]
      : [],
  )
}

export function useChat(userId: number) {
  const storageKey = `chat-${userId}`
  const [messages, setMessages] = useState<Message[]>([])
  const [sessionId, setSessionId] = useState(() => localStorage.getItem(storageKey) ?? crypto.randomUUID())
  const controller = useRef<AbortController | null>(null)

  // Remember which chat is open, then bring back its saved messages after a refresh.
  useEffect(() => {
    localStorage.setItem(storageKey, sessionId)
    let current = true
    loadHistory(sessionId)
      .then((history) => { if (current) setMessages((now) => (now.length ? now : toMessages(history))) })
      .catch(() => {}) // An old chat that does not load should not block a new question.
    return () => { current = false }
  }, [storageKey, sessionId])

  // Stop a running answer when the user logs out.
  useEffect(() => () => controller.current?.abort(), [])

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
