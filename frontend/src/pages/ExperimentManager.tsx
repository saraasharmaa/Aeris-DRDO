import { useState } from 'react'
import { api, type Experiment, type ModelRow } from '../api'
import { Badge, Banner, Btn, Card, DataTable, EmptyState, ErrorBox, Field, PageHeader, Spinner, fmt, inputCls, statusTone, useAsync, usePoll } from '../components/ui'

interface Detail extends Experiment { models: ModelRow[] }
interface Cmp { items: { experiment: Experiment; results: { title: string; split: string; metrics: Record<string, number> }[] }[] }

const DEFAULTS = { name: 'flir-density-run', epochs: 12, batch_size: 64, lr: 0.002, seed: 42, img_size: 128, max_train: '' as string, degrade_prob: 0.3, cls_threshold_count: 5, run_fusion: true, fog_severity: 0.6 }

export default function ExperimentManager() {
  const list = useAsync(() => api.get<{ items: Experiment[] }>('/experiments'), [])
  const [f, setF] = useState(DEFAULTS)
  const [err, setErr] = useState<Error | null>(null); const [busy, setBusy] = useState(false)
  const [sel, setSel] = useState<string | null>(null); const [checked, setChecked] = useState<string[]>([]); const [cmp, setCmp] = useState<Cmp | null>(null)
  const active = list.data?.items.some((e) => e.status === 'running' || e.status === 'queued') ?? false
  usePoll(list.reload, 3000, active)
  const set = <K extends keyof typeof DEFAULTS>(k: K, v: (typeof DEFAULTS)[K]) => setF({ ...f, [k]: v })
  const submit = async () => {
    setBusy(true); setErr(null)
    try {
      const body = { ...f, max_train: f.max_train === '' ? null : Number(f.max_train) }
      const r = await api.post<{ id: string }>('/experiments', body); list.reload(); setSel(r.id)
    } catch (e) { setErr(e as Error); list.reload() } finally { setBusy(false) }
  }
  const doCompare = async () => { setErr(null); try { setCmp(await api.get<Cmp>(`/experiments/compare?ids=${checked.join(',')}`)) } catch (e) { setErr(e as Error) } }
  return (
    <div>
      <PageHeader title="Experiment Manager" subtitle="Create reproducible, configuration-driven training runs. Each run is a subprocess logged to SQLite and MLflow; results appear in the Evaluation Centre only when the run completes." />
      <ErrorBox error={err} />
      <div className="grid gap-4 xl:grid-cols-[minmax(300px,380px)_1fr]">
        <Card title="New experiment">
          <form onSubmit={(e) => { e.preventDefault(); void submit() }} className="space-y-3">
            <Field label="Name"><input aria-label="Experiment name" className={inputCls} value={f.name} onChange={(e) => set('name', e.target.value)} required maxLength={80} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Epochs"><input aria-label="Epochs" type="number" min={1} max={100} className={inputCls} value={f.epochs} onChange={(e) => set('epochs', +e.target.value)} /></Field>
              <Field label="Seed"><input aria-label="Seed" type="number" min={0} className={inputCls} value={f.seed} onChange={(e) => set('seed', +e.target.value)} /></Field>
              <Field label="Learning rate"><input aria-label="Learning rate" type="number" step="0.0005" className={inputCls} value={f.lr} onChange={(e) => set('lr', +e.target.value)} /></Field>
              <Field label="Batch size"><input aria-label="Batch size" type="number" min={8} className={inputCls} value={f.batch_size} onChange={(e) => set('batch_size', +e.target.value)} /></Field>
              <Field label="Image size"><select aria-label="Image size" className={inputCls} value={f.img_size} onChange={(e) => set('img_size', +e.target.value)}>{[64, 96, 128].map((x) => <option key={x}>{x}</option>)}</select></Field>
              <Field label="Max train images" hint="empty = all"><input aria-label="Max train images" type="number" min={100} className={inputCls} value={f.max_train} onChange={(e) => set('max_train', e.target.value)} /></Field>
              <Field label="Degrade prob."><input aria-label="Degrade probability" type="number" step="0.1" min={0} max={1} className={inputCls} value={f.degrade_prob} onChange={(e) => set('degrade_prob', +e.target.value)} /></Field>
              <Field label="Binary cut (count ≥)"><input aria-label="Binary threshold" type="number" min={1} className={inputCls} value={f.cls_threshold_count} onChange={(e) => set('cls_threshold_count', +e.target.value)} /></Field>
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.run_fusion} onChange={(e) => set('run_fusion', e.target.checked)} />Run exploratory fusion evaluation</label>
            <Btn type="submit" disabled={busy}>{busy ? 'Launching…' : 'Launch experiment'}</Btn>
            <p className="text-xs text-slate2-500">Trains thermal and RGB probabilistic encoders (MSE baseline and Gaussian-NLL), evaluates on val and test, logs to MLflow. Duration depends on hardware (≈35 min on the reference Apple-silicon machine for the defaults).</p>
          </form>
        </Card>
        <div className="space-y-4">
          <Card title="Experiment history" right={<span className="flex gap-2"><Btn variant="ghost" onClick={list.reload}>Refresh</Btn><Btn variant="ghost" disabled={checked.length < 2} onClick={doCompare}>Compare selected ({checked.length})</Btn></span>}>
            {list.loading && !list.data ? <Spinner /> : list.error ? <ErrorBox error={list.error} retry={list.reload} /> : list.data!.items.length === 0 ? <EmptyState title="No experiments yet" hint="Launch your first run with the form." /> : (
              <DataTable rows={list.data!.items} rowKey={(r) => r.id} onRow={(r) => setSel(r.id)}
                cols={[{ key: 'sel', header: '', render: (r) => <input type="checkbox" aria-label={`Select ${r.name}`} checked={checked.includes(r.id)} onClick={(e) => e.stopPropagation()} onChange={(e) => setChecked(e.target.checked ? [...checked, r.id] : checked.filter((x) => x !== r.id))} />, value: () => '' },
                  { key: 'name', header: 'Name' }, { key: 'status', header: 'Status', render: (r) => <Badge tone={statusTone(r.status)}>{r.status}</Badge> },
                  { key: 'device', header: 'Device' }, { key: 'created_at', header: 'Created' }, { key: 'duration_s', header: 'Duration', align: 'right', render: (r) => (r.duration_s ? `${Math.round(r.duration_s)} s` : '—') }, { key: 'n_results', header: 'Results', align: 'right' }]} />)}
          </Card>
          {cmp && <Card title="Comparison (test split, non-fusion)" right={<Btn variant="ghost" onClick={() => setCmp(null)}>Close</Btn>}><Compare c={cmp} /></Card>}
          {sel && <Detail id={sel} onClose={() => setSel(null)} onChanged={list.reload} />}
        </div>
      </div>
    </div>
  )
}

function Compare({ c }: { c: Cmp }) {
  const titles = Array.from(new Set(c.items.flatMap((i) => i.results.filter((r) => r.split.endsWith('test')).map((r) => r.title))))
  if (titles.length === 0) return <EmptyState title="No completed test results in the selected experiments" />
  return (
    <DataTable search={false} rows={titles.map((t) => ({ t }))} rowKey={(r) => r.t} pageSize={30}
      cols={[{ key: 't', header: 'Model · variant · split' }, ...c.items.map((i, k) => ({ key: `e${k}`, header: `${i.experiment.name} (seed ${String(i.experiment.config.seed)})`, align: 'right' as const,
        value: () => '', render: ({ t }: { t: string }) => { const m = i.results.find((r) => r.title === t)?.metrics; return m ? <span className="tabular-nums">NLL {fmt(m.nll)} · ECE {fmt(m.ece_reg)} · RMSE {fmt(m.rmse)}</span> : '—' } }))]} />
  )
}

function Detail({ id, onClose, onChanged }: { id: string; onClose: () => void; onChanged: () => void }) {
  const d = useAsync(() => api.get<Detail>(`/experiments/${id}`), [id])
  const log = useAsync(() => api.get<{ lines: string[]; stderr_tail: string }>(`/experiments/${id}/log?tail=200`), [id])
  const live = d.data?.status === 'running' || d.data?.status === 'queued'
  usePoll(() => { d.reload(); log.reload() }, 3000, live)
  const [err, setErr] = useState<Error | null>(null)
  const del = async () => { try { await api.del(`/experiments/${id}`); onChanged(); onClose() } catch (e) { setErr(e as Error) } }
  if (d.loading && !d.data) return <Spinner />
  if (d.error) return <ErrorBox error={d.error} />
  const e = d.data!
  return (
    <Card title={`${e.name} · ${e.id}`} right={<span className="flex gap-2"><Btn variant="danger" disabled={live} onClick={del}>Delete</Btn><Btn variant="ghost" onClick={onClose}>Close</Btn></span>}>
      <ErrorBox error={err} />
      <div className="mb-3 flex flex-wrap items-center gap-2"><Badge tone={statusTone(e.status)}>{e.status}</Badge>{e.device && <Badge>{e.device}</Badge>}{e.mlflow_run_id && <Badge tone="info">MLflow run {e.mlflow_run_id.slice(0, 8)}</Badge>}</div>
      {e.error && <Banner tone="bad">{e.error}</Banner>}
      <div className="grid gap-4 lg:grid-cols-2">
        <div><div className="mb-1 text-xs uppercase text-slate2-400">Configuration</div><pre className="max-h-64 overflow-auto rounded border border-ink-700 bg-ink-900 p-2 text-xs">{JSON.stringify(e.config, null, 2)}</pre></div>
        <div><div className="mb-1 text-xs uppercase text-slate2-400">Registered models ({e.models.length})</div>
          {e.models.length === 0 ? <div className="text-sm text-slate2-400">None yet.</div> : <ul className="space-y-1 text-sm">{e.models.map((m) => <li key={m.id} className="rounded border border-ink-700 px-2 py-1">{m.name} <span className="text-xs text-slate2-400">{m.params?.toLocaleString()} params</span></li>)}</ul>}</div>
      </div>
      <div className="mt-3 text-xs uppercase text-slate2-400">Run log {live && <span className="text-steel-300">(live)</span>}</div>
      <pre aria-label="Run log" className="mt-1 max-h-72 overflow-auto rounded border border-ink-700 bg-ink-900 p-2 text-xs text-slate2-300">{log.data?.lines.join('\n') || 'No log output yet.'}{log.data?.stderr_tail ? '\n--- stderr ---\n' + log.data.stderr_tail : ''}</pre>
    </Card>
  )
}
