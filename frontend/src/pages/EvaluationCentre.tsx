import { useState } from 'react'
import { api, qs, type Experiment, type ResultRow } from '../api'
import { Chart, PALETTE } from '../components/Chart'
import { Badge, Banner, Btn, Card, DataTable, EmptyState, ErrorBox, Field, PageHeader, Select, Spinner, Stat, fmt, inputCls, useAsync } from '../components/ui'

interface Agg { items: { title: string; split: string; n_runs: number; experiments: string[]; metrics: Record<string, { mean: number; std: number | null }> }[] }
interface FusionRow { method: string; subset: string; condition: string; target: string; n: number; nll: number; ece_reg: number; rmse: number; mean_sigma: number }

const pm = (m: { mean: number; std: number | null } | undefined, d = 3) => (m ? `${fmt(m.mean, d)}${m.std !== null ? ` ± ${fmt(m.std, d)}` : ''}` : '—')

export default function EvaluationCentre() {
  const [tab, setTab] = useState<'aggregate' | 'results' | 'fusion' | 'imported'>('aggregate')
  return (
    <div>
      <PageHeader title="Evaluation Centre" subtitle="Metrics computed by AERIS runs, or imported from external artifacts. Every row names its dataset split, configuration, model version and source. Nothing here is a fabricated target." />
      <div className="mb-4 flex gap-2 border-b border-ink-700 pb-2" role="tablist">
        {([['aggregate', 'Aggregate across seeds'], ['results', 'Individual results'], ['fusion', 'Fusion (exploratory)'], ['imported', 'Imported artifacts']] as const).map(([k, l]) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={`rounded px-3 py-1 text-sm ${tab === k ? 'bg-ink-700 text-slate-50' : 'text-slate2-400 hover:text-slate-200'}`}>{l}</button>))}
      </div>
      {tab === 'aggregate' && <Aggregate />}{tab === 'results' && <Results source="" />}{tab === 'fusion' && <Fusion />}{tab === 'imported' && <Results source="imported" />}
    </div>
  )
}

function Aggregate() {
  const a = useAsync(() => api.get<Agg>('/results/aggregate'), [])
  if (a.loading) return <Spinner />
  if (a.error) return <ErrorBox error={a.error} retry={a.reload} />
  const items = a.data!.items
  if (items.length === 0) return <EmptyState title="No completed experiments yet" hint="Run an experiment in the Experiment Manager. Until one completes there are no verified metrics to show." />
  const test = items.filter((i) => i.split.endsWith('_test'))
  const mk = (key: string) => ({ type: 'bar' as const, name: key, x: test.map((t) => t.title.replace(' · test', '')), y: test.map((t) => t.metrics[key]?.mean ?? null),
    error_y: { type: 'data' as const, array: test.map((t) => t.metrics[key]?.std ?? 0), visible: true, color: '#8393b2' } })
  return (
    <div className="space-y-4">
      <Banner tone="info">Mean ± sample standard deviation over {Math.max(...items.map((i) => i.n_runs))} independent training seeds. “val” rows for the MSE and temperature-scaled variants are in-sample for σ / temperature, which are fitted on val; use <b>test</b> for conclusions.</Banner>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Test NLL (lower is better)"><Chart label="Test NLL by model" height={320} data={[mk('nll')]} layout={{ margin: { l: 52, r: 8, t: 8, b: 130 }, xaxis: { tickangle: -35 } }} /></Card>
        <Card title="Test interval calibration error (lower is better)"><Chart label="Test calibration error by model" height={320} data={[{ ...mk('ece_reg'), marker: { color: '#5fb49c' } }]} layout={{ margin: { l: 52, r: 8, t: 8, b: 130 }, xaxis: { tickangle: -35 } }} /></Card>
      </div>
      <Card title="All aggregated metrics">
        <DataTable rows={items} rowKey={(r) => r.title + r.split} pageSize={30}
          cols={[{ key: 'title', header: 'Model · variant · split' }, { key: 'n_runs', header: 'Seeds', align: 'right' },
            { key: 'nll', header: 'NLL', align: 'right', value: (r) => r.metrics.nll?.mean ?? null, render: (r) => pm(r.metrics.nll) },
            { key: 'ece_reg', header: 'ECE (interval)', align: 'right', value: (r) => r.metrics.ece_reg?.mean ?? null, render: (r) => pm(r.metrics.ece_reg) },
            { key: 'rmse', header: 'RMSE', align: 'right', value: (r) => r.metrics.rmse?.mean ?? null, render: (r) => pm(r.metrics.rmse) },
            { key: 'cls_accuracy', header: 'Binary acc.', align: 'right', value: (r) => r.metrics.cls_accuracy?.mean ?? null, render: (r) => pm(r.metrics.cls_accuracy) },
            { key: 'cls_precision', header: 'Precision', align: 'right', value: (r) => r.metrics.cls_precision?.mean ?? null, render: (r) => pm(r.metrics.cls_precision) },
            { key: 'cls_recall', header: 'Recall', align: 'right', value: (r) => r.metrics.cls_recall?.mean ?? null, render: (r) => pm(r.metrics.cls_recall) },
            { key: 'cls_ece', header: 'Binary ECE', align: 'right', value: (r) => r.metrics.cls_ece?.mean ?? null, render: (r) => pm(r.metrics.cls_ece) }]} />
      </Card>
    </div>
  )
}

function Results({ source }: { source: string }) {
  const [split, setSplit] = useState(''); const [q, setQ] = useState(''); const [task, setTask] = useState(source ? '' : 'density_regression+derived_binary'); const [sel, setSel] = useState<string | null>(null)
  const r = useAsync(() => api.get<{ items: ResultRow[] }>(`/results?${qs({ split, q, task, source })}`), [split, q, task, source])
  const del = async (id: string) => { await api.del(`/results/${id}`); setSel(null); r.reload() }
  return (
    <div className="space-y-4">
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Search title"><input className={inputCls} aria-label="Search results" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. thermal gaussian" /></Field>
        <Field label="Dataset split"><Select label="Split filter" value={split} onChange={setSplit} options={[{ value: '', label: 'All' }, ...['thermal_val', 'thermal_test', 'rgb_val', 'rgb_test'].map((x) => ({ value: x, label: x }))]} /></Field>
        <Field label="Task"><Select label="Task filter" value={task} onChange={setTask} options={[{ value: '', label: 'All' }, { value: 'density_regression+derived_binary', label: 'density regression' }, { value: 'fusion_exploratory', label: 'fusion (exploratory)' }]} /></Field>
      </div>
      {r.loading && !r.data ? <Spinner /> : r.error ? <ErrorBox error={r.error} retry={r.reload} /> : r.data!.items.length === 0 ? (
        <EmptyState title={source ? 'No imported artifacts' : 'No results match'} hint={source ? 'Import one from the Model Registry.' : 'Complete an experiment or relax the filters.'} />) : (
        <DataTable rows={r.data!.items} rowKey={(x) => x.id} onRow={(x) => setSel(x.id)} pageSize={12}
          cols={[{ key: 'title', header: 'Result' }, { key: 'dataset_split', header: 'Split' }, { key: 'source', header: 'Source', render: (x) => x.verified ? <Badge tone="ok">AERIS run</Badge> : <Badge tone="warn">imported</Badge> },
            { key: 'nll', header: 'NLL', align: 'right', value: (x) => x.metrics.nll ?? null, render: (x) => fmt(x.metrics.nll) }, { key: 'ece', header: 'ECE', align: 'right', value: (x) => x.metrics.ece_reg ?? x.metrics.ece ?? null, render: (x) => fmt(x.metrics.ece_reg ?? x.metrics.ece) },
            { key: 'rmse', header: 'RMSE', align: 'right', value: (x) => x.metrics.rmse ?? null, render: (x) => fmt(x.metrics.rmse) }]} />)}
      {sel && <Detail id={sel} onClose={() => setSel(null)} onDelete={source ? del : undefined} />}
    </div>
  )
}

function Detail({ id, onClose, onDelete }: { id: string; onClose: () => void; onDelete?: (id: string) => void }) {
  const d = useAsync(() => api.get<ResultRow>(`/results/${id}`), [id])
  if (d.loading) return <Spinner />
  if (d.error) return <ErrorBox error={d.error} />
  const x = d.data!, c = x.curves
  const cfg = x.config as Record<string, unknown>
  const sc = c?.scatter
  const lat = c?.latency as Record<string, { median_ms: number; p95_ms: number }> | undefined
  const imported = !x.verified
  return (
    <Card title={x.title} right={<span className="flex gap-2">{onDelete && imported && <Btn variant="danger" onClick={() => onDelete(x.id)}>Delete</Btn>}<Btn variant="ghost" onClick={onClose}>Close</Btn></span>}>
      <div className="mb-3 grid gap-2 text-sm md:grid-cols-2">
        <div><span className="text-slate2-400">Dataset split:</span> {x.dataset_split}</div><div><span className="text-slate2-400">Task:</span> {x.task}</div>
        <div><span className="text-slate2-400">Model version:</span> {x.model_version ?? '—'}</div><div><span className="text-slate2-400">Experiment:</span> {x.experiment_id ?? '— (imported)'}</div>
        <div className="md:col-span-2"><span className="text-slate2-400">Source:</span> {x.verified ? 'Computed by the AERIS runner in this repository' : x.source.replace('imported:', 'Imported — ')} {x.verified ? <Badge tone="ok">verified</Badge> : <Badge tone="warn">not reproduced by AERIS</Badge>}</div>
        {typeof cfg.split_note === 'string' && cfg.split_note && <div className="md:col-span-2 text-warn">{cfg.split_note}</div>}
        {typeof cfg.caveat === 'string' && <div className="md:col-span-2 text-warn">Caveat: {cfg.caveat}</div>}
      </div>
      <div className="mb-4 grid grid-cols-2 gap-2 md:grid-cols-4 lg:grid-cols-6">{Object.entries(x.metrics).filter(([k]) => !['tp', 'fp', 'fn', 'tn'].includes(k)).map(([k, v]) => <Stat key={k} label={k} value={Number.isInteger(v) ? v : fmt(v)} />)}</div>
      <div className="grid gap-4 lg:grid-cols-2">
        {c?.interval_levels && <Chart label="Interval calibration curve" height={280} data={[
          { type: 'scatter', mode: 'lines', x: [0, 1], y: [0, 1], name: 'ideal', line: { dash: 'dot', color: '#64748f' } },
          { type: 'scatter', mode: 'lines+markers', x: c.interval_levels, y: c.interval_observed, name: 'observed', line: { color: '#7f9fd6' } }]}
          layout={{ title: { text: 'Regression calibration: coverage of central p-intervals', font: { size: 12 } }, xaxis: { title: { text: 'nominal coverage p' }, range: [0, 1] }, yaxis: { title: { text: 'observed coverage' }, range: [0, 1] } }} />}
        {c?.reliability && c.reliability.length > 0 && <Chart label="Reliability diagram" height={280} data={[
          { type: 'scatter', mode: 'lines', x: [0.5, 1], y: [0.5, 1], name: 'ideal', line: { dash: 'dot', color: '#64748f' } },
          { type: 'scatter', mode: 'lines+markers', x: c.reliability.map((b) => b.conf), y: c.reliability.map((b) => b.acc), name: 'observed', marker: { size: c.reliability.map((b) => Math.max(6, Math.min(24, Math.sqrt(b.count)))) }, line: { color: '#5fb49c' } }]}
          layout={{ title: { text: 'Reliability: accuracy vs confidence', font: { size: 12 } }, xaxis: { title: { text: 'confidence' } }, yaxis: { title: { text: 'accuracy' } } }} />}
        {c?.sigma_hist && <Chart label="Uncertainty distribution" height={280} data={[{ type: 'bar', x: c.sigma_hist.edges.slice(0, -1), y: c.sigma_hist.counts, marker: { color: '#d4a45a' } }]} layout={{ title: { text: 'Predictive σ distribution', font: { size: 12 } }, xaxis: { title: { text: 'σ' } }, yaxis: { title: { text: 'frames' } } }} />}
        {sc && <Chart label="Predicted versus true" height={280} data={[{ type: 'scatter', mode: 'markers', x: sc.y, y: sc.mu, marker: { color: sc.sigma, colorscale: 'Viridis', size: 5, showscale: true, colorbar: { title: { text: 'σ' } } }, name: 'frames' },
          { type: 'scatter', mode: 'lines', x: [0, Math.max(...sc.y)], y: [0, Math.max(...sc.y)], line: { dash: 'dot', color: '#64748f' }, name: 'ideal' }]} layout={{ title: { text: 'Predicted μ vs true log(1+count) (400 sampled frames)', font: { size: 12 } }, xaxis: { title: { text: 'true' } }, yaxis: { title: { text: 'predicted μ' } } }} />}
        {lat && Object.keys(lat).length > 0 && typeof Object.values(lat)[0] === 'object' && <Chart label="Latency" height={240} data={[{ type: 'bar', name: 'median', x: Object.keys(lat), y: Object.values(lat).map((v) => v.median_ms), marker: { color: PALETTE[0] } }, { type: 'bar', name: 'p95', x: Object.keys(lat), y: Object.values(lat).map((v) => v.p95_ms), marker: { color: PALETTE[2] } }]}
          layout={{ barmode: 'group', title: { text: 'Single-image forward latency (ms, batch 1, desktop hardware)', font: { size: 12 } } }} />}
      </div>
      {x.provenance && <p className="mt-3 text-xs text-slate2-400">{x.provenance}</p>}
    </Card>
  )
}

function Fusion() {
  const ex = useAsync(() => api.get<{ items: Experiment[] }>('/experiments?status=completed'), [])
  const [eid, setEid] = useState('')
  const id = eid || ex.data?.items[0]?.id || ''
  const f = useAsync(() => (id ? api.get<{ items: FusionRow[]; caveat: string }>(`/results/fusion?experiment_id=${id}`) : Promise.resolve(null)), [id])
  const [target, setTarget] = useState('mean_label'); const [cond, setCond] = useState('')
  if (ex.loading) return <Spinner />
  if (ex.error) return <ErrorBox error={ex.error} />
  if (!ex.data!.items.length) return <EmptyState title="No completed experiment" hint="Fusion results are produced by a completed run with both modalities and the Gaussian-NLL loss." />
  const rows = (f.data?.items ?? []).filter((r) => r.target === target)
  const conds = Array.from(new Set((f.data?.items ?? []).map((r) => r.condition)))
  const c = cond || conds[0] || ''
  const sel = rows.filter((r) => r.condition === c)
  const methods = Array.from(new Set(sel.map((r) => r.method))); const subsets = ['both', 'rgb_only', 'thermal_only', 'none']
  return (
    <div className="space-y-4">
      <Banner tone="warn">Exploratory. RGB and thermal encoders were trained separately on <b>unpaired</b> splits and are applied to test frames matched only by video/frame index; spatial alignment and labels are independent per modality. Independence of the two predictive errors is <b>not</b> guaranteed, which is exactly what precision-weighted fusion assumes. {f.data?.caveat}</Banner>
      <div className="grid gap-3 md:grid-cols-3">
        <Field label="Experiment"><Select label="Experiment" value={id} onChange={setEid} options={ex.data!.items.map((e) => ({ value: e.id, label: `${e.name} (${e.id})` }))} /></Field>
        <Field label="Evaluate against"><Select label="Target" value={target} onChange={setTarget} options={['mean_label', 'thermal_label', 'rgb_label'].map((x) => ({ value: x, label: x }))} /></Field>
        <Field label="Condition"><Select label="Condition" value={c} onChange={setCond} options={conds.map((x) => ({ value: x, label: x }))} /></Field>
      </div>
      {f.loading ? <Spinner /> : f.error ? <ErrorBox error={f.error} /> : sel.length === 0 ? <EmptyState title="No fusion results for this experiment" hint="This run did not execute the fusion stage." /> : (<>
        <div className="grid gap-4 lg:grid-cols-2">
          {([['nll', 'NLL (lower is better)'], ['ece_reg', 'Interval calibration error (lower is better)']] as const).map(([k, t]) => (
            <Card key={k} title={t}><Chart label={t} height={300} data={methods.map((m, i) => ({ type: 'bar' as const, name: m, x: subsets, y: subsets.map((s) => sel.find((r) => r.method === m && r.subset === s)?.[k] ?? null), marker: { color: PALETTE[i] } }))} layout={{ barmode: 'group', xaxis: { title: { text: 'available sensors' } } }} /></Card>))}
        </div>
        <Card title="Table"><DataTable rows={sel} rowKey={(r) => r.method + r.subset} cols={[{ key: 'method', header: 'Method' }, { key: 'subset', header: 'Sensors' }, { key: 'n', header: 'Frames', align: 'right' }, { key: 'nll', header: 'NLL', align: 'right', render: (r) => fmt(r.nll) }, { key: 'ece_reg', header: 'ECE', align: 'right', render: (r) => fmt(r.ece_reg) }, { key: 'rmse', header: 'RMSE', align: 'right', render: (r) => fmt(r.rmse) }, { key: 'mean_sigma', header: 'mean σ', align: 'right', render: (r) => fmt(r.mean_sigma) }]} /></Card></>)}
    </div>
  )
}
