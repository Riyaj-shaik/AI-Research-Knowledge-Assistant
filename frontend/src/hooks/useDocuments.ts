import { useCallback, useEffect, useState } from 'react'
import { deleteDocument, listDocuments, retryDocument, uploadDocument } from '../api'
import type { DocumentInfo } from '../types'

const POLL_MS = 1500
const message = (error: unknown) => (error instanceof Error ? error.message : 'Something went wrong.')

export function useDocuments() {
  const [documents, setDocuments] = useState<DocumentInfo[]>([])
  const [loading, setLoading] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const refresh = useCallback(
    () =>
      listDocuments()
        .then(setDocuments)
        .catch((e) => setError(message(e)))
        .finally(() => setLoading(false)),
    [],
  )

  useEffect(() => {
    void refresh()
  }, [refresh])

  // Indexing runs in the background on the server, so poll only while something is unfinished.
  const working = documents.some((d) => d.processing_status === 'pending' || d.processing_status === 'processing')
  useEffect(() => {
    if (!working) return
    const timer = setInterval(() => void refresh(), POLL_MS)
    return () => clearInterval(timer)
  }, [working, refresh])

  const upload = async (files: File[]) => {
    setError(null)
    setUploading(true)
    try {
      for (const file of files) await uploadDocument(file)
    } catch (e) {
      setError(message(e))
    } finally {
      setUploading(false)
      await refresh()
    }
  }

  const change = async (action: (docId: string) => Promise<void>, docId: string) => {
    setError(null)
    try {
      await action(docId)
    } catch (e) {
      setError(message(e))
    }
    await refresh()
  }

  const remove = (docId: string) => change(deleteDocument, docId)
  const retry = (docId: string) => change(retryDocument, docId)

  return { documents, loading, uploading, error, upload, remove, retry }
}
