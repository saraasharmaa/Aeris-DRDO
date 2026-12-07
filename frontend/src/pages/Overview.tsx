import { Link } from 'react-router-dom'
import { api } from '../api'
import { Badge, Banner, Card, DataTable, EmptyState, ErrorBox, PageHeader, Spinner, Stat, fmtInt, statusTone, useAsync } from '../components/ui'

interface OverviewData {
  dataset: { indexed: boolean; indexed_at: string | null; integrity_ok: boolean | null; splits: Record<string, { n_images: number; n_annotations: number; modality: string; role: string }> }
  experiments: { status: string; n: number }[]; models: { source: string; n: number }[]; results: { verified: number; n: number }[]
  recent_experiments: { id: string; name: string; status: string; created_at: string; duration_s: number | null }[]
}
interface Status { items: { id: string; question: string; status: string; detail: string }[] }

export default function Overview() {
  const ov = useAsync(() => api.get<OverviewData>('/overview'), [])
  const rs = useAsync(() => api.get<Status>('/research-status'), [])
  if (ov.loading) return <Spinner />
  if (ov.error) return <ErrorBox error={ov.error} retry={ov.reload} />
  const d = ov.data!
  const sum = (k: 'n_images' | 'n_annotations') => Object.values(d.dataset.splits).reduce((a, s) => a + s[k], 0)
  const verified = d.results.find((r) => r.verified === 1)?.n ?? 0
  const imported = d.results.find((r) => r.verified === 0)?.n ?? 0
  const nExp = d.experiments.reduce((a, e) => a + e.n, 0)
  return (
    <div>
      <PageHeader title="Research Overview"
        subtitle="AERIS studies how probabilistic per-sensor predictions can be fused with precision-weighted Bayesian inference when sensors degrade or are missing. Every number on this page is read live from the local database." />
      <Banner tone="info">Offline civilian research platform. Synthetic demonstrations (Bayesian Laboratory) are kept separate from empirical results (Evaluation Centre).</Banner>
      <div className="mb-5 grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Indexed images" value={fmtInt(sum('n_images'))} sub={d.dataset.indexed ? `across ${Object.keys(d.dataset.splits).length} splits` : 'not indexed'} />
        <Stat label="Annotations" value={fmtInt(sum('n_annotations'))} />
        <Stat label="Experiments" value={nExp} sub={d.experiments.map((e) => `${e.n} ${e.status}`).join(' · ') || 'none yet'} />
        <Stat label="Verified results" value={verified} sub="computed by AERIS runner" />
        <Stat label="Imported results" value={imported} sub="unverified, source-labelled" />
      </div>
      {!d.dataset.indexed && <EmptyState title="Dataset not indexed" hint="Open the Dataset Explorer and run indexing to enable every other page." action={<Link className="text-steel-300 underline" to="/dataset">Go to Dataset Explorer</Link>} />}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Research questions: honest status">
          {rs.loading ? <Spinner /> : rs.error ? <ErrorBox error={rs.error} /> : (
            <ul className="space-y-3">
              {rs.data!.items.map((i) => (
                <li key={i.id} className="rounded-lg border border-ink-700 bg-ink-800 p-3">
                  <div className="flex items-center gap-2"><span className="font-mono text-xs text-steel-300">{i.id}</span><Badge tone={statusTone(i.status)}>{i.status.replace('_', ' ')}</Badge></div>
                  <div className="mt-1 text-sm text-slate-100">{i.question}</div>
                  <div className="mt-1 text-xs text-slate2-400">{i.detail}</div>
                </li>))}
            </ul>)}
        </Card>
        <Card title="Recent experiments" right={<Link className="text-xs text-steel-300 underline" to="/experiments">Manage</Link>}>
          {d.recent_experiments.length === 0 ? <EmptyState title="No experiments yet" hint="Create one in the Experiment Manager." /> : (
            <DataTable search={false} rows={d.recent_experiments} rowKey={(r) => r.id}
              cols={[{ key: 'name', header: 'Name' }, { key: 'status', header: 'Status', render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
                { key: 'created_at', header: 'Created' }, { key: 'duration_s', header: 'Duration', align: 'right', render: (r) => (r.duration_s ? `${Math.round(r.duration_s)} s` : '—') }]} />)}
        </Card>
        <Card title="Dataset splits" className="lg:col-span-2">
          {Object.keys(d.dataset.splits).length === 0 ? <EmptyState title="Nothing indexed" /> : (
            <DataTable search={false} rows={Object.entries(d.dataset.splits).map(([k, v]) => ({ split: k, ...v }))} rowKey={(r) => r.split}
              cols={[{ key: 'split', header: 'Split' }, { key: 'modality', header: 'Modality' }, { key: 'role', header: 'Role' },
                { key: 'n_images', header: 'Images', align: 'right', render: (r) => fmtInt(r.n_images) }, { key: 'n_annotations', header: 'Annotations', align: 'right', render: (r) => fmtInt(r.n_annotations) }]} />)}
          {d.dataset.integrity_ok === false && <div className="mt-3 text-xs text-warn">Integrity check reported findings; see Dataset Explorer → Integrity.</div>}
        </Card>
      </div>
    </div>
  )
}
