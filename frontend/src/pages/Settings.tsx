import { useState } from 'react'
import { api } from '../api'
import { Badge, Banner, Btn, Card, DataTable, ErrorBox, Field, PageHeader, Select, Spinner, inputCls, useAsync } from '../components/ui'

interface S {
  settings: { data_dir: string; default_seed: number; thumb_size: number; artifacts_dir: string; db_path: string; mlflow_uri: string; log_level: string }
  system: { python: string; platform: string; torch: string; numpy: string; compute_device: string; cpu_count: number }
  data_discovery: Record<string, { path: string; exists: boolean; has_coco: boolean; has_raw_tiff: boolean; modality: string; role: string }>
}

export default function SettingsPage() {
  const s = useAsync(() => api.get<S>('/settings'), [])
  const logs = useAsync(() => api.get<{ lines: string[] }>('/system/logs?n=150'), [])
  const [form, setForm] = useState<{ data_dir: string; default_seed: string; thumb_size: string } | null>(null)
  const [err, setErr] = useState<Error | null>(null); const [msg, setMsg] = useState<string | null>(null)
  if (s.loading && !s.data) return <Spinner />
  if (s.error) return <ErrorBox error={s.error} retry={s.reload} />
  const d = s.data!
  const f = form ?? { data_dir: d.settings.data_dir, default_seed: String(d.settings.default_seed), thumb_size: String(d.settings.thumb_size) }
  const save = async () => {
    setErr(null); setMsg(null)
    try { await api.put('/settings', { data_dir: f.data_dir, default_seed: Number(f.default_seed), thumb_size: Number(f.thumb_size) }); setMsg('Settings saved. A changed data directory requires re-indexing in Dataset Explorer.'); setForm(null); s.reload() } catch (e) { setErr(e as Error) }
  }
  return (
    <div>
      <PageHeader title="System Settings" subtitle="Environment, dataset location and run defaults. Values are validated by the backend and persisted in SQLite." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Configuration">
          <ErrorBox error={err} />{msg && <Banner tone="info">{msg}</Banner>}
          <div className="space-y-3">
            <Field label="FLIR dataset directory" hint="Must contain the images_*/video_* split folders with coco.json."><input aria-label="Data directory" className={inputCls} value={f.data_dir} onChange={(e) => setForm({ ...f, data_dir: e.target.value })} /></Field>
            <Field label="Default seed"><input aria-label="Default seed" type="number" min={0} className={inputCls} value={f.default_seed} onChange={(e) => setForm({ ...f, default_seed: e.target.value })} /></Field>
            <Field label="Thumbnail size (px)"><Select label="Thumbnail size" value={f.thumb_size} onChange={(v) => setForm({ ...f, thumb_size: v })} options={['64', '96', '128'].map((x) => ({ value: x, label: x }))} /></Field>
            <Btn onClick={save} disabled={!form}>Save settings</Btn>
          </div>
        </Card>
        <Card title="Environment">
          <dl className="grid grid-cols-[130px_1fr] gap-y-1.5 text-sm">
            {([['Python', d.system.python], ['Platform', d.system.platform], ['PyTorch', d.system.torch], ['NumPy', d.system.numpy], ['Compute device', d.system.compute_device], ['CPU cores', d.system.cpu_count], ['Database', d.settings.db_path], ['MLflow store', d.settings.mlflow_uri], ['Artifacts', d.settings.artifacts_dir]] as const).map(([k, v]) => <div key={k} className="contents"><dt className="text-slate2-400">{k}</dt><dd className="break-all">{v}</dd></div>)}
          </dl>
        </Card>
        <Card title="Dataset discovery" className="lg:col-span-2">
          <DataTable search={false} rows={Object.entries(d.data_discovery).map(([k, v]) => ({ k, ...v }))} rowKey={(r) => r.k}
            cols={[{ key: 'k', header: 'Split' }, { key: 'modality', header: 'Modality' }, { key: 'exists', header: 'Directory', render: (r) => <Badge tone={r.exists ? 'ok' : 'bad'}>{r.exists ? 'found' : 'missing'}</Badge> }, { key: 'has_coco', header: 'coco.json', render: (r) => <Badge tone={r.has_coco ? 'ok' : 'bad'}>{r.has_coco ? 'found' : 'missing'}</Badge> }, { key: 'has_raw_tiff', header: 'Raw TIFF', render: (r) => (r.has_raw_tiff ? 'yes' : 'no') }, { key: 'path', header: 'Path' }]} />
        </Card>
        <Card title="Backend log (structured JSON lines)" className="lg:col-span-2" right={<Btn variant="ghost" onClick={logs.reload}>Refresh</Btn>}>
          <pre aria-label="Backend log" className="max-h-72 overflow-auto rounded border border-ink-700 bg-ink-900 p-2 text-xs text-slate2-300">{logs.data?.lines.join('\n') || 'No log lines yet.'}</pre>
        </Card>
      </div>
    </div>
  )
}
