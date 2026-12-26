import { useCallback, useState } from 'react'
import { Chat } from './Chat'
import { DocumentPanel } from './DocumentPanel'
import { SourceViewer } from './SourceViewer'
import { useChat } from '../hooks/useChat'
import { useDocuments } from '../hooks/useDocuments'
import { useFileDrop } from '../hooks/useFileDrop'
import type { Source, User } from '../types'

/** Everything a logged-in user sees. */
export function Workspace({ user, onLogOut, notice }: { user: User; onLogOut: () => void; notice: string | null }) {
  const { documents, loading, uploading, error, upload, remove, retry } = useDocuments()
  const chat = useChat(user.id)
  const [excluded, setExcluded] = useState<Set<string>>(new Set())
  const [openSource, setOpenSource] = useState<Source | null>(null)
  const closeSource = useCallback(() => setOpenSource(null), [])
  const dragging = useFileDrop((files) => void upload(files))

  const activeIds = documents
    .filter((d) => d.processing_status === 'ready' && !excluded.has(d.doc_id))
    .map((d) => d.doc_id)

  const toggle = (docId: string) =>
    setExcluded((current) => {
      const next = new Set(current)
      if (!next.delete(docId)) next.add(docId)
      return next
    })

  const removeDocument = (docId: string) => {
    if (openSource?.doc_id === docId) setOpenSource(null)
    void remove(docId)
  }

  return (
    <div className="flex h-full flex-col lg:flex-row">
      <DocumentPanel
        documents={documents}
        loading={loading}
        uploading={uploading}
        error={error}
        excluded={excluded}
        onToggle={toggle}
        onUpload={(files) => void upload(files)}
        onRemove={removeDocument}
        onRetry={(docId) => void retry(docId)}
      />
      <Chat
        messages={chat.messages}
        streaming={chat.streaming}
        account={user.is_demo ? 'Demo' : user.email}
        onLogOut={onLogOut}
        notice={notice}
        activeCount={activeIds.length}
        onAsk={(question) => void chat.ask(question, activeIds)}
        onStop={chat.stop}
        onReset={() => { chat.reset(); setOpenSource(null) }}
        onOpenSource={setOpenSource}
      />
      {openSource && <SourceViewer source={openSource} onClose={closeSource} />}
      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-20 grid place-items-center bg-marker text-5xl font-bold text-[#14151a] lg:text-7xl">
          Drop your PDF
        </div>
      )}
    </div>
  )
}
