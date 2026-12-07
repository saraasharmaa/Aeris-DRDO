import { useState } from 'react'
import { api, qs, type DatasetSummary, type ImageRow, type SplitStats } from '../api'
import { Chart } from '../components/Chart'
import { Badge, Banner, Btn, Card, DataTable, EmptyState, ErrorBox, Field, PageHeader, Select, Spinner, Stat, fmt, fmtInt, inputCls, useAsync, useDebounced, usePoll } from '../components/ui'

interface ImgList { total: number; page: number; page_size: number; items: ImageRow[] }
interface Detail extends ImageRow { annotations: { category: string; x: number; y: number; w: number; h: number; occluded: string | null }[]; has_raw_tiff: boolean; bytes: number }
interface Facets { scene: string[]; hours: string[]; categories: string[]; weather: string[] }

function barOf(obj: Record<string, number>, name: string, horizontal = false) {
  const e = Object.entries(obj).sort((a, b) => b[1] - a[1])
  const k = e.map((x) => x[0]), v = e.map((x) => x[1])
  return [{ type: 'bar' as const, name, x: horizontal ? v : k, y: horizontal ? k : v, orientation: horizontal ? ('h' as const) : ('v' as const), marker: { color: '#6385c3' } }]
}

function Viewer({ split, id, onClose }: { split: string; id: number; onClose: () => void }) {
  const d = useAsync(() => api.get<Detail>(`/dataset/images/${split}/${id}`), [split, id])
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-black/70 p-4" role="dialog" aria-label="Image viewer">
      <div className="max-h-full w-full max-w-5xl overflow-auto rounded-xl border border-ink-600 bg-ink-850 p-4">
        <div className="mb-3 flex items-center justify-between"><h3 className="font-semibold">{split} · image {id}</h3><Btn variant="ghost" onClick={onClose}>Close</Btn></div>
        {d.loading ? <Spinner /> : d.error ? <ErrorBox error={d.error} /> : (
          <div className="grid gap-4 md:grid-cols-[2fr_1fr]">
            <img alt={`annotated ${d.data!.file_name}`} className="w-full rounded border border-ink-700" src={`/api/dataset/image-file/${split}/${id}?boxes=true&width=1100&cmap=none`} />
            <div className="space-y-2 text-sm">
              <div className="break-all font-mono text-xs text-slate2-300">{d.data!.file_name}</div>
              <div>{d.data!.width}×{d.data!.height} · {(d.data!.bytes / 1024).toFixed(0)} KiB</div>
              <div>video <span className="font-mono text-xs">{d.data!.video_id}</span></div>
              <div className="flex flex-wrap gap-1">{d.data!.hours && <Badge>{d.data!.hours}</Badge>}{d.data!.scene && <Badge>{d.data!.scene}</Badge>}{d.data!.weather && <Badge>{d.data!.weather}</Badge>}{d.data!.has_raw_tiff && <Badge tone="info">16-bit TIFF</Badge>}</div>
              <div className="text-xs uppercase tracking-wide text-slate2-400">Annotations ({d.data!.annotations.length})</div>
              <div className="max-h-64 overflow-auto rounded border border-ink-700">
                <table className="w-full text-xs"><tbody>{d.data!.annotations.map((a, i) => <tr key={i} className="border-b border-ink-700"><td className="px-2 py-1">{a.category}</td><td className="px-2 py-1 text-right tabular-nums">{a.w}×{a.h}</td></tr>)}</tbody></table>
              </div>
            </div>
          </div>)}
      </div>
    </div>
  )
}

export default function DatasetExplorer() {
  const sum = useAsync(() => api.get<DatasetSummary>('/dataset/summary'), [])
  const [split, setSplit] = useState('thermal_train')
  const [tab, setTab] = useState<'stats' | 'browse' | 'integrity' | 'pairing' | 'provenance'>('stats')
  const [deep, setDeep] = useState(false)
  const [startErr, setStartErr] = useState<Error | null>(null)
  usePoll(sum.reload, 1500, sum.data?.job.state === 'running')

  if (sum.loading && !sum.data) return <Spinner />
  if (sum.error) return <ErrorBox error={sum.error} retry={sum.reload} />
  const s = sum.data!
  const st = s.splits[split] as SplitStats | undefined
  const running = s.job.state === 'running'
  const start = async () => {
    setStartErr(null)
    try { await api.post(`/dataset/reindex?deep=${deep}`); sum.reload() } catch (e) { setStartErr(e as Error) }
  }
  return (
    <div>
      <PageHeader title="Dataset Explorer" subtitle="FLIR ADAS: discovery, indexing, integrity, annotation statistics and provenance. Raw files are only ever read."
        right={<div className="flex items-center gap-3">
          <label className="flex items-center gap-1.5 text-xs text-slate2-300"><input type="checkbox" checked={deep} onChange={(e) => setDeep(e.target.checked)} />Deep decode (slow)</label>
          <Btn onClick={start} disabled={running}>{running ? `Indexing ${s.job.current ?? ''}…` : s.indexed ? 'Re-index dataset' : 'Index dataset'}</Btn></div>} />
      <ErrorBox error={startErr} />
      {s.job.state === 'failed' && <ErrorBox error={new Error(s.job.error ?? 'Indexing failed')} />}
      {!s.indexed ? <EmptyState title="Dataset not indexed yet" hint="Click “Index dataset”. This reads every coco.json and checks each image file; it takes about 10 seconds." /> : (<>
        <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Splits">
          {Object.keys(s.splits).map((k) => (
            <button key={k} role="tab" aria-selected={split === k} onClick={() => setSplit(k)}
              className={`rounded-md border px-3 py-1.5 text-sm ${split === k ? 'border-steel-500 bg-steel-600/25 text-steel-300' : 'border-ink-600 text-slate2-300 hover:bg-ink-800'}`}>{k}</button>))}
        </div>
        <div className="mb-4 flex flex-wrap gap-2 border-b border-ink-700 pb-2" role="tablist" aria-label="Sections">
          {(['stats', 'browse', 'integrity', 'pairing', 'provenance'] as const).map((t) => (
            <button key={t} role="tab" aria-selected={tab === t} onClick={() => setTab(t)} className={`rounded px-3 py-1 text-sm capitalize ${tab === t ? 'bg-ink-700 text-slate-50' : 'text-slate2-400 hover:text-slate-200'}`}>{t}</button>))}
        </div>
        {tab === 'stats' && st && <Stats st={st} />}
        {tab === 'browse' && <Browse split={split} />}
        {tab === 'integrity' && <Integrity s={s} />}
        {tab === 'pairing' && <Pairing s={s} />}
        {tab === 'provenance' && <Card title="Provenance and licensing"><dl className="space-y-3 text-sm">{Object.entries(s.provenance).map(([k, v]) => <div key={k}><dt className="text-xs uppercase tracking-wide text-slate2-400">{k.replace(/_/g, ' ')}</dt><dd className="text-slate-200">{v}</dd></div>)}</dl><div className="mt-3 text-xs text-slate2-500">Indexed at {s.indexed_at}</div></Card>}
      </>)}
    </div>
  )
}

function Stats({ st }: { st: SplitStats }) {
  const hist = st.annotations_per_image.hist
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
        <Stat label="Images" value={fmtInt(st.n_images)} sub={`${st.n_videos} videos`} /><Stat label="Annotations" value={fmtInt(st.n_annotations)} />
        <Stat label="Per image (mean)" value={fmt(st.annotations_per_image.mean, 1)} sub={`median ${st.annotations_per_image.median}, max ${st.annotations_per_image.max}`} />
        <Stat label="Empty images" value={fmtInt(st.annotations_per_image.zero_annotation_images)} /><Stat label="Raw 16-bit TIFF" value={fmtInt(st.raw_tiff_files)} />
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Class distribution (bounding boxes)"><Chart label="Class distribution" height={340} data={barOf(st.categories, 'boxes', true)} layout={{ margin: { l: 110, r: 16, t: 10, b: 36 }, yaxis: { autorange: 'reversed' }, xaxis: { type: 'log', title: { text: 'count (log scale)' } } }} /></Card>
        <Card title="Annotations per image"><Chart label="Annotations per image" height={340} data={[{ type: 'bar', x: hist.map((_, i) => i), y: hist, marker: { color: '#5fb49c' } }]} layout={{ xaxis: { title: { text: 'annotations (≥40 pooled)' } }, yaxis: { title: { text: 'images' } } }} /></Card>
        <Card title="Resolutions"><DataTable search={false} rows={Object.entries(st.resolutions).map(([k, v]) => ({ k, v }))} rowKey={(r) => r.k} cols={[{ key: 'k', header: 'Width×Height' }, { key: 'v', header: 'Images', align: 'right', render: (r) => fmtInt(r.v) }]} /></Card>
        <Card title="Context metadata (where provided)">
          {Object.keys(st.hours).length + Object.keys(st.scene).length === 0 ? <EmptyState title="No context metadata" hint="Test videos carry only a video id." /> : (
            <div className="grid grid-cols-2 gap-2"><Chart label="Time of day" height={220} data={barOf(st.hours, 'hours')} layout={{ title: { text: 'Time of day', font: { size: 12 } } }} /><Chart label="Scene" height={220} data={barOf(st.scene, 'scene')} layout={{ title: { text: 'Scene', font: { size: 12 } } }} /></div>)}
        </Card>
      </div>
    </div>
  )
}

function Browse({ split }: { split: string }) {
  const [q, setQ] = useState(''); const [scene, setScene] = useState(''); const [hours, setHours] = useState(''); const [category, setCategory] = useState('')
  const [page, setPage] = useState(1); const [open, setOpen] = useState<number | null>(null)
  const dq = useDebounced(q)
  const f = useAsync(() => api.get<Facets>(`/dataset/facets?split=${split}`), [split])
  const list = useAsync(() => api.get<ImgList>(`/dataset/images?${qs({ split, q: dq, scene, hours, category, page, page_size: 24 })}`), [split, dq, scene, hours, category, page])
  const opts = (a: string[] | undefined, all: string) => [{ value: '', label: all }, ...(a ?? []).map((x) => ({ value: x, label: x }))]
  return (
    <div>
      <div className="mb-4 grid gap-3 md:grid-cols-4">
        <Field label="Search file / video id"><input className={inputCls} aria-label="Search images" value={q} onChange={(e) => { setQ(e.target.value); setPage(1) }} placeholder="e.g. video-24ys" /></Field>
        <Field label="Scene"><Select label="Scene" value={scene} onChange={(v) => { setScene(v); setPage(1) }} options={opts(f.data?.scene, 'All scenes')} /></Field>
        <Field label="Time of day"><Select label="Time of day" value={hours} onChange={(v) => { setHours(v); setPage(1) }} options={opts(f.data?.hours, 'Any')} /></Field>
        <Field label="Contains class"><Select label="Class" value={category} onChange={(v) => { setCategory(v); setPage(1) }} options={opts(f.data?.categories, 'Any class')} /></Field>
      </div>
      {list.error && <ErrorBox error={list.error} retry={list.reload} />}
      {list.loading && !list.data ? <Spinner /> : list.data && (list.data.total === 0 ? <EmptyState title="No images match these filters" hint="Relax a filter or clear the search." /> : (<>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 lg:grid-cols-6">
          {list.data.items.map((r) => (
            <button key={r.image_id} onClick={() => setOpen(r.image_id)} className="group overflow-hidden rounded-lg border border-ink-700 bg-ink-800 text-left hover:border-steel-500" aria-label={`Open image ${r.image_id}`}>
              <img loading="lazy" alt={r.file_name} src={`/api/dataset/image-file/${split}/${r.image_id}?width=320`} className="aspect-[5/4] w-full object-cover" />
              <div className="px-2 py-1.5 text-[11px] text-slate2-300"><div>#{r.image_id} · {r.width}×{r.height}</div><div>{r.n_annotations} boxes{r.scene ? ` · ${r.scene}` : ''}</div></div>
            </button>))}
        </div>
        <div className="mt-4 flex items-center justify-between text-sm text-slate2-300">
          <span>{list.data.total.toLocaleString()} images</span>
          <span className="flex items-center gap-2"><Btn variant="ghost" disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</Btn><span>page {page} / {Math.ceil(list.data.total / list.data.page_size)}</span><Btn variant="ghost" disabled={page * list.data.page_size >= list.data.total} onClick={() => setPage(page + 1)}>Next</Btn></span>
        </div></>))}
      {open !== null && <Viewer split={split} id={open} onClose={() => setOpen(null)} />}
    </div>
  )
}

function Integrity({ s }: { s: DatasetSummary }) {
  const rows = Object.values(s.splits)
  return (
    <div className="space-y-4">
      <Card title="Integrity checks per split">
        <DataTable search={false} rows={rows} rowKey={(r) => r.split}
          cols={[{ key: 'split', header: 'Split' }, { key: 'n', header: 'Images checked', align: 'right', value: (r) => r.integrity.checked_images, render: (r) => fmtInt(r.integrity.checked_images) },
            { key: 'ok', header: 'Result', value: (r) => (r.integrity.ok ? 'clean' : 'findings'), render: (r) => <Badge tone={r.integrity.ok ? 'ok' : 'warn'}>{r.integrity.ok ? 'clean' : 'findings'}</Badge> },
            { key: 'c', header: 'Details', value: (r) => JSON.stringify(r.integrity.counts), render: (r) => <span className="font-mono text-xs text-slate2-300">{Object.keys(r.integrity.counts).length ? JSON.stringify(r.integrity.counts) : 'no missing/corrupt files, sizes match COCO, boxes in bounds'}</span> }]} />
        <p className="mt-3 text-xs text-slate2-400">Checks: file exists, image header readable, size equals COCO width/height, duplicate ids, orphan annotations, degenerate / out-of-bounds boxes, files on disk not referenced by COCO. Quick mode reads image headers; “Deep decode” fully decodes every file.</p>
      </Card>
      {rows.filter((r) => r.integrity.problems_sample.length > 0).map((r) => (
        <Card key={r.split} title={`Findings: ${r.split}`}><pre className="max-h-48 overflow-auto text-xs text-slate2-300">{JSON.stringify(r.integrity.problems_sample, null, 2)}</pre></Card>))}
    </div>
  )
}

function Pairing({ s }: { s: DatasetSummary }) {
  const p = s.pairing
  if (!p) return <EmptyState title="No pairing analysis" />
  return (
    <div className="space-y-4">
      <Banner tone="warn">{p.conclusion}</Banner>
      <Card title="Video-id overlap between RGB and thermal splits">
        <DataTable search={false} rows={Object.entries(p.video_id_overlap).map(([k, v]) => ({ k, ...v }))} rowKey={(r) => r.k}
          cols={[{ key: 'k', header: 'Role' }, { key: 'rgb_videos', header: 'RGB videos', align: 'right' }, { key: 'thermal_videos', header: 'Thermal videos', align: 'right' }, { key: 'shared_video_ids', header: 'Shared ids', align: 'right' }]} />
      </Card>
      <Card title="Test videos matched by identical frame range and length">
        <DataTable search={false} rows={p.test_video_signature_matches} rowKey={(r) => r.rgb_video}
          cols={[{ key: 'rgb_video', header: 'RGB video' }, { key: 'thermal_video', header: 'Thermal video' }, { key: 'frames', header: 'Frames', align: 'right' },
            { key: 'frame_start', header: 'First–last', render: (r) => `${r.frame_start}–${r.frame_end}` },
            { key: 'count_correlation', header: 'Box-count correlation', align: 'right', render: (r) => fmt(r.count_correlation, 2) }]} />
        <p className="mt-2 text-xs text-slate2-400">Correlation of per-frame annotation counts is only weak supporting evidence: the sensors have different fields of view and are annotated independently. “—” means one sequence has constant counts.</p>
      </Card>
    </div>
  )
}
