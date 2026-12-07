import { useState } from 'react'
import Markdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { api } from '../api'
import { Banner, Card, EmptyState, ErrorBox, PageHeader, Spinner, useAsync } from '../components/ui'

interface DocList { items: { id: string; title: string; path: string; available: boolean }[]; pdf_available: boolean; pdf_name: string }

export default function Documentation() {
  const list = useAsync(() => api.get<DocList>('/docs'), [])
  const [id, setId] = useState('readme')
  const doc = useAsync(() => api.get<{ title: string; markdown: string }>(`/docs/${id}`), [id])
  if (list.loading) return <Spinner />
  if (list.error) return <ErrorBox error={list.error} retry={list.reload} />
  return (
    <div>
      <PageHeader title="Technical Documentation" subtitle="Repository documents rendered from the files in this project, plus the complete technical PDF." />
      {list.data!.pdf_available ? <Banner tone="info">Complete technical documentation: <a className="underline" href="/api/docs/pdf" target="_blank" rel="noreferrer">{list.data!.pdf_name}</a></Banner> : <Banner tone="warn">The technical PDF has not been generated yet. Run <code>python scripts/build_pdf.py</code>.</Banner>}
      <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
        <nav aria-label="Documents" className="space-y-1">
          {list.data!.items.map((d) => (
            <button key={d.id} disabled={!d.available} onClick={() => setId(d.id)} className={`block w-full rounded-md px-3 py-2 text-left text-sm disabled:opacity-40 ${id === d.id ? 'bg-steel-600/25 text-steel-300' : 'text-slate2-300 hover:bg-ink-800'}`}>{d.title}</button>))}
        </nav>
        <Card>
          {doc.loading ? <Spinner /> : doc.error ? <ErrorBox error={doc.error} retry={doc.reload} /> : !doc.data!.markdown.trim() ? <EmptyState title="Empty document" /> : (
            <article className="prose-aeris" data-testid="doc-body"><Markdown remarkPlugins={[remarkGfm]}>{doc.data!.markdown}</Markdown></article>)}
        </Card>
      </div>
    </div>
  )
}
