import { expect, test } from 'vitest'
import { readEvents } from './api'

function streamOf(bytes: Uint8Array, size: number) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (let i = 0; i < bytes.length; i += size) controller.enqueue(bytes.slice(i, i + size))
      controller.close()
    },
  })
}

// One byte at a time splits events, JSON and the multi-byte ₹ character.
test.each([1, 7, 1000])('reads events when the network splits them every %i bytes', async (size) => {
  const text = 'event: sources\ndata: []\n\nevent: token\ndata: "₹500\\n\\nper day"\n\nevent: done\ndata: {"session_id":"s"}\n\n'
  const events = []
  for await (const event of readEvents(streamOf(new TextEncoder().encode(text), size))) events.push(event)
  expect(events).toEqual([
    { type: 'sources', data: [] },
    { type: 'token', data: '₹500\n\nper day' },
    { type: 'done', data: { session_id: 's' } },
  ])
})
