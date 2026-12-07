import { useState } from 'react'
import { api, qs, type ImageRow, type PairMatch } from '../api'
import { Chart } from '../components/Chart'
import { Banner, Btn, Card, EmptyState, ErrorBox, Field, PageHeader, Select, Spinner, Stat, fmt, inputCls, useAsync } from '../components/ui'

interface Stats { dtype: string; shape: number[]; min: number; max: number; mean: number; std: number; rms_contrast: number; entropy_bits: number; laplacian_variance: number; percentiles: Record<string, number>; hist: { counts: number[]; edges: number[] } }
interface ImgList { total: number; items: ImageRow[] }

function Panel({ title, split, id, cmap, boxes, raw, lo, hi, kind, sev }: { title: string; split: string; id: number; cmap: string; boxes: boolean; raw: boolean; lo: number; hi: number; kind: string; sev: number }) {
  const stats = useAsync(() => api.get<Stats>(`/sensors/stats/${split}/${id}?raw=${raw}`), [split, id, raw])
  const src = `/api/dataset/image-file/${split}/${id}?${qs({ width: 1000, cmap, boxes, raw, lo, hi, degrade_kind: kind, severity: sev })}`
  return (
    <Card title={title}>
      <img alt={`${title} frame`} src={src} className="w-full rounded border border-ink-700" />
      {stats.loading ? <Spinner label="Computing statistics…" /> : stats.error ? <ErrorBox error={stats.error} /> : (
        <div className="mt-3 space-y-3">
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Stat label="dtype" value={stats.data!.dtype} sub={stats.data!.shape.join('×')} /><Stat label="mean ± std" value={`${fmt(stats.data!.mean, 0)} ± ${fmt(stats.data!.std, 0)}`} />
            <Stat label="RMS contrast" value={fmt(stats.data!.rms_contrast, 3)} /><Stat label="entropy (bits)" value={fmt(stats.data!.entropy_bits, 2)} sub={`sharpness ${fmt(stats.data!.laplacian_variance, 1)}`} />
          </div>
          <Chart label={`${title} intensity histogram`} height={180} data={[{ type: 'bar', x: stats.data!.hist.edges.slice(0, -1), y: stats.data!.hist.counts, marker: { color: '#6385c3' } }]} layout={{ margin: { l: 44, r: 8, t: 8, b: 30 }, xaxis: { title: { text: 'intensity' } } }} />
        </div>)}
    </Card>
  )
}

export default function SensorExplorer() {
  const [mode, setMode] = useState<'single' | 'paired'>('single')
  const [cmap, setCmap] = useState('none'); const [boxes, setBoxes] = useState(false); const [raw, setRaw] = useState(false)
  const [lo, setLo] = useState(1); const [hi, setHi] = useState(99); const [kind, setKind] = useState('none'); const [sev, setSev] = useState(0.5)
  return (
    <div>
      <PageHeader title="Sensor Data Explorer" subtitle="Inspect RGB and thermal frames with real signal statistics, colormaps, 16-bit radiometric data and the synthetic degradations described in the methodology." />
      <div className="mb-4 flex gap-2" role="tablist">
        {(['single', 'paired'] as const).map((m) => <button key={m} role="tab" aria-selected={mode === m} onClick={() => setMode(m)} className={`rounded-md border px-3 py-1.5 text-sm ${mode === m ? 'border-steel-500 bg-steel-600/25 text-steel-300' : 'border-ink-600 text-slate2-300'}`}>{m === 'single' ? 'Single frame' : 'Frame-matched test videos'}</button>)}
      </div>
      <Card className="mb-4" title="Display and degradation controls">
        <div className="grid gap-3 md:grid-cols-3 lg:grid-cols-6">
          <Field label="Colormap"><Select label="Colormap" value={cmap} onChange={setCmap} options={['none', 'inferno', 'jet', 'turbo', 'bone'].map((x) => ({ value: x, label: x }))} /></Field>
          <Field label="Degradation"><Select label="Degradation" value={kind} onChange={setKind} options={['none', 'fog', 'contrast', 'noise'].map((x) => ({ value: x, label: x }))} /></Field>
          <Field label={`Severity ${sev.toFixed(2)}`}><input aria-label="Severity" type="range" min={0} max={1} step={0.05} value={sev} onChange={(e) => setSev(+e.target.value)} className="w-full" /></Field>
          <Field label="Annotation boxes"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} />Overlay</label></Field>
          <Field label="Raw 16-bit (thermal)"><label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={raw} onChange={(e) => setRaw(e.target.checked)} />Use TIFF</label></Field>
          <Field label={`Stretch ${lo}–${hi} %`}><div className="flex gap-1"><input aria-label="Low percentile" type="range" min={0} max={49} value={lo} onChange={(e) => setLo(+e.target.value)} className="w-1/2" /><input aria-label="High percentile" type="range" min={51} max={100} value={hi} onChange={(e) => setHi(+e.target.value)} className="w-1/2" /></div></Field>
        </div>
        <p className="mt-2 text-xs text-slate2-500">Degradations are applied only to the displayed copy (the raw file is untouched). Percentile stretch applies to 16-bit TIFF display.</p>
      </Card>
      {mode === 'single' ? <Single cmap={cmap} boxes={boxes} raw={raw} lo={lo} hi={hi} kind={kind} sev={sev} /> : <Paired cmap={cmap} boxes={boxes} lo={lo} hi={hi} kind={kind} sev={sev} />}
    </div>
  )
}

function Single(p: { cmap: string; boxes: boolean; raw: boolean; lo: number; hi: number; kind: string; sev: number }) {
  const [split, setSplit] = useState('thermal_val'); const [idx, setIdx] = useState(0)
  const list = useAsync(() => api.get<ImgList>(`/dataset/images?${qs({ split, page: idx + 1, page_size: 1 })}`), [split, idx])
  const row = list.data?.items[0]
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Split"><Select label="Split" value={split} onChange={(v) => { setSplit(v); setIdx(0) }} options={['thermal_train', 'thermal_val', 'thermal_test', 'rgb_train', 'rgb_val', 'rgb_test'].map((x) => ({ value: x, label: x }))} /></Field>
        <Field label={`Frame index (0–${Math.max((list.data?.total ?? 1) - 1, 0)})`}><input aria-label="Frame index" type="number" min={0} max={(list.data?.total ?? 1) - 1} value={idx} onChange={(e) => setIdx(Math.max(0, +e.target.value))} className={`${inputCls} w-28`} /></Field>
        <Btn variant="ghost" onClick={() => setIdx(Math.max(0, idx - 1))}>Previous</Btn><Btn variant="ghost" onClick={() => setIdx(idx + 1)}>Next</Btn>
      </div>
      {list.error && <ErrorBox error={list.error} retry={list.reload} />}
      {list.loading && !row ? <Spinner /> : !row ? <EmptyState title="No frame at this index" hint="The dataset may not be indexed, or the index is out of range." /> :
        <Panel title={`${split} · ${row.file_name.slice(5, 30)}…`} split={split} id={row.image_id} cmap={p.cmap} boxes={p.boxes} raw={p.raw && split.startsWith('thermal') && !split.endsWith('test')} lo={p.lo} hi={p.hi} kind={p.kind} sev={p.sev} />}
    </div>
  )
}

function Paired(p: { cmap: string; boxes: boolean; lo: number; hi: number; kind: string; sev: number }) {
  const pairs = useAsync(() => api.get<{ pairs: PairMatch[]; caveat: string }>('/sensors/test-pairs'), [])
  const [sel, setSel] = useState(0); const [frame, setFrame] = useState<number | null>(null)
  const pr = pairs.data?.pairs[sel]
  const f = frame ?? pr?.frame_start ?? 0
  const ids = useAsync(() => (pr ? api.get<{ rgb_image_id: number; thermal_image_id: number }>(`/sensors/pair-frame?${qs({ rgb_video: pr.rgb_video, thermal_video: pr.thermal_video, frame: f })}`) : Promise.resolve(null)), [pr?.rgb_video, f])
  if (pairs.loading) return <Spinner />
  if (pairs.error) return <ErrorBox error={pairs.error} retry={pairs.reload} />
  if (!pr) return <EmptyState title="No matched test videos" />
  return (
    <div className="space-y-4">
      <Banner tone="warn">{pairs.data!.caveat}</Banner>
      <div className="flex flex-wrap items-end gap-3">
        <Field label="Video pair"><Select label="Video pair" value={String(sel)} onChange={(v) => { setSel(+v); setFrame(null) }} options={pairs.data!.pairs.map((x, i) => ({ value: String(i), label: `${x.rgb_video.slice(0, 6)}… ↔ ${x.thermal_video.slice(0, 6)}… (${x.frames} frames)` }))} /></Field>
        <Field label={`Frame ${f}`}><input aria-label="Frame number" type="range" min={pr.frame_start} max={pr.frame_end} value={f} onChange={(e) => setFrame(+e.target.value)} className="w-64" /></Field>
      </div>
      {ids.error && <ErrorBox error={ids.error} />}
      {ids.data && <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="RGB" split="rgb_test" id={ids.data.rgb_image_id} cmap="none" boxes={p.boxes} raw={false} lo={p.lo} hi={p.hi} kind={p.kind} sev={p.sev} />
        <Panel title="Thermal" split="thermal_test" id={ids.data.thermal_image_id} cmap={p.cmap} boxes={p.boxes} raw={false} lo={p.lo} hi={p.hi} kind={p.kind} sev={p.sev} /></div>}
    </div>
  )
}
