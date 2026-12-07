import { useState } from 'react'
import { api, type ModelRow } from '../api'
import { Badge, Banner, Btn, Card, DataTable, EmptyState, ErrorBox, PageHeader, Spinner, fmtInt, useAsync } from '../components/ui'

const EXAMPLE = `{
  "schema_version": "aeris.result.v1",
  "title": "Example external benchmark (replace with real data)",
  "model_name": "my-civilian-detector",
  "model_version": "v1.0",
  "dataset": "FLIR ADAS v2",
  "dataset_split": "images_thermal_val",
  "task": "object_detection",
  "source": "Own training run, commit abc123, 2026-01-01",
  "config": {"epochs": 50},
  "metrics": {"map50": 0.0},
  "calibration_bins": [{"conf": 0.55, "acc": 0.5, "count": 100}]
}`

export default function ModelRegistry() {
  const m = useAsync(() => api.get<{ items: ModelRow[] }>('/models'), [])
  const [text, setText] = useState(''); const [err, setErr] = useState<Error | null>(null); const [ok, setOk] = useState<string | null>(null)
  const doImport = async () => {
    setErr(null); setOk(null)
    let body: unknown
    try { body = JSON.parse(text) } catch (e) { setErr(new Error(`Not valid JSON: ${(e as Error).message}`)); return }
    try { const r = await api.post<{ id: string }>('/results/import', body); setOk(`Imported as result ${r.id} (marked UNVERIFIED).`); setText(''); m.reload() } catch (e) { setErr(e as Error) }
  }
  const onFile = (f: File | undefined) => { if (f) void f.text().then(setText) }
  return (
    <div>
      <PageHeader title="Model Registry" subtitle="Models trained by AERIS runs and external civilian benchmark artifacts. Imported artifacts are always labelled with their source and never counted as verified AERIS results." />
      <Card title="Registered models">
        {m.loading && !m.data ? <Spinner /> : m.error ? <ErrorBox error={m.error} retry={m.reload} /> : m.data!.items.length === 0 ? <EmptyState title="No models registered" hint="Run an experiment or import a benchmark artifact below." /> : (
          <DataTable rows={m.data!.items} rowKey={(r) => r.id}
            cols={[{ key: 'name', header: 'Name' }, { key: 'version', header: 'Version' }, { key: 'modality', header: 'Modality' }, { key: 'loss', header: 'Variant' },
              { key: 'params', header: 'Params', align: 'right', render: (r) => fmtInt(r.params) },
              { key: 'source', header: 'Source', render: (r) => r.source.startsWith('imported:') ? <Badge tone="warn" >imported · {r.source.slice(9, 40)}</Badge> : <Badge tone="ok">trained in AERIS</Badge> },
              { key: 'experiment_name', header: 'Experiment' }, { key: 'n_results', header: 'Results', align: 'right' }, { key: 'created_at', header: 'Registered' }]} />)}
      </Card>
      <Card className="mt-4" title="Import a benchmark artifact (schema aeris.result.v1)">
        <Banner tone="info">Only import results from legitimate civilian research you can attribute. The <code>source</code> field is mandatory and is displayed wherever the numbers appear. Imported rows are not reproduced by AERIS.</Banner>
        <ErrorBox error={err} />
        {ok && <Banner tone="info">{ok}</Banner>}
        <textarea aria-label="Artifact JSON" value={text} onChange={(e) => setText(e.target.value)} rows={10} placeholder="Paste artifact JSON…" className="w-full rounded-md border border-ink-600 bg-ink-900 p-2 font-mono text-xs" />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <Btn onClick={doImport} disabled={!text.trim()}>Validate and import</Btn>
          <Btn variant="ghost" onClick={() => setText(EXAMPLE)}>Insert schema example</Btn>
          <label className="cursor-pointer rounded-md border border-ink-600 px-3 py-1.5 text-sm hover:bg-ink-700">Load file…<input aria-label="Artifact file" type="file" accept="application/json,.json" className="hidden" onChange={(e) => onFile(e.target.files?.[0])} /></label>
        </div>
      </Card>
    </div>
  )
}
