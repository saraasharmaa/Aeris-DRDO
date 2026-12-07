import { useEffect, useState } from 'react'
import { api } from '../api'
import { Chart, PALETTE } from '../components/Chart'
import { Badge, Banner, Btn, Card, ErrorBox, Field, PageHeader, Spinner, fmt, useAsync, useDebounced } from '../components/ui'

interface Sensor { name: string; mean: number; variance: number; available: boolean }
interface FuseOut {
  result: { defined: boolean; mean: number | null; variance: number | null; precision: number; weights: Record<string, number>; used: string[]; excluded: string[]; note: string }
  grid: { x: number[]; pdfs: Record<string, number[]> }; assumptions: string[]
}
interface SimOut { defined: boolean; n_trials: number; empirical_variance?: number; theoretical_variance?: number; empirical_mean?: number; individual_empirical_variance?: (number | null)[]; individual_theoretical_variance?: (number | null)[]; note?: string; sample_fused?: number[] }

const PRESETS: Record<string, Sensor[]> = {
  'Clear day: both informative': [{ name: 'thermal', mean: 10.4, variance: 1.5, available: true }, { name: 'optical', mean: 9.6, variance: 1.0, available: true }],
  'Fog: optical degraded': [{ name: 'thermal', mean: 10.2, variance: 0.8, available: true }, { name: 'optical', mean: 7.5, variance: 9.0, available: true }],
  'Optical failed': [{ name: 'thermal', mean: 10.2, variance: 0.8, available: true }, { name: 'optical', mean: 9.0, variance: 1.0, available: false }],
  'All sensors failed': [{ name: 'thermal', mean: 10.2, variance: 0.8, available: false }, { name: 'optical', mean: 9.0, variance: 1.0, available: false }],
}

export default function BayesLab() {
  const [sensors, setSensors] = useState<Sensor[]>(PRESETS['Fog: optical degraded'])
  const [usePrior, setUsePrior] = useState(false)
  const [prior, setPrior] = useState({ mean: 8, variance: 25 })
  const dbn = useDebounced({ sensors, usePrior, prior }, 150)
  const out = useAsync(() => api.post<FuseOut>('/bayes/fuse', {
    observations: dbn.sensors, prior_mean: dbn.usePrior ? dbn.prior.mean : undefined, prior_variance: dbn.usePrior ? dbn.prior.variance : undefined }), [JSON.stringify(dbn)])
  const [sim, setSim] = useState<SimOut | null>(null); const [simErr, setSimErr] = useState<Error | null>(null); const [simBusy, setSimBusy] = useState(false)
  const [trials, setTrials] = useState(20000); const [truth, setTruth] = useState(10)
  useEffect(() => { setSim(null) }, [JSON.stringify(sensors)])
  const upd = (i: number, p: Partial<Sensor>) => setSensors(sensors.map((s, j) => (j === i ? { ...s, ...p } : s)))
  const runSim = async () => {
    setSimBusy(true); setSimErr(null)
    try { setSim(await api.post<SimOut>('/bayes/simulate', { true_value: truth, variances: sensors.map((s) => s.variance), available: sensors.map((s) => s.available), n_trials: trials, seed: 0 })) } catch (e) { setSimErr(e as Error) } finally { setSimBusy(false) }
  }
  const r = out.data?.result
  const traces = out.data ? Object.entries(out.data.grid.pdfs).map(([k, y], i) => ({
    type: 'scatter' as const, mode: 'lines' as const, name: k, x: out.data!.grid.x, y,
    line: { width: k === 'fused' ? 3.5 : 2, color: k === 'fused' ? '#e6edf9' : k === 'prior' ? '#64748f' : PALETTE[i % PALETTE.length], dash: k === 'prior' ? ('dot' as const) : ('solid' as const) },
  })) : []
  return (
    <div>
      <PageHeader title="Bayesian Laboratory" subtitle="Precision-weighted fusion of independent Gaussian observations. All inputs here are synthetic and chosen by you; nothing on this page is a trained-model result." right={<Badge tone="warn">SYNTHETIC DEMONSTRATION</Badge>} />
      <div className="mb-4 flex flex-wrap gap-2">{Object.keys(PRESETS).map((k) => <Btn key={k} variant="ghost" onClick={() => setSensors(PRESETS[k])}>{k}</Btn>)}</div>
      <div className="grid gap-4 xl:grid-cols-[minmax(320px,1fr)_2fr]">
        <div className="space-y-4">
          {sensors.map((s, i) => (
            <Card key={i} title={<span className="flex items-center gap-2">{s.name}{!s.available && <Badge tone="bad">unavailable</Badge>}</span>}
              right={<span className="flex items-center gap-3 text-xs"><label className="flex items-center gap-1"><input type="checkbox" aria-label={`${s.name} available`} checked={s.available} onChange={(e) => upd(i, { available: e.target.checked })} />available</label>
                {sensors.length > 1 && <button className="text-bad" aria-label={`Remove ${s.name}`} onClick={() => setSensors(sensors.filter((_, j) => j !== i))}>remove</button>}</span>}>
              <div className={s.available ? '' : 'opacity-40'}>
                <Field label={`Mean μ = ${s.mean.toFixed(2)}`}><input aria-label={`${s.name} mean`} type="range" min={0} max={20} step={0.1} value={s.mean} onChange={(e) => upd(i, { mean: +e.target.value })} className="w-full" /></Field>
                <Field label={`Variance σ² = ${s.variance.toFixed(2)}  (precision ${(1 / s.variance).toFixed(2)})`}><input aria-label={`${s.name} variance`} type="range" min={0.1} max={25} step={0.1} value={s.variance} onChange={(e) => upd(i, { variance: +e.target.value })} className="w-full" /></Field>
              </div>
            </Card>))}
          <div className="flex gap-2"><Btn variant="ghost" disabled={sensors.length >= 5} onClick={() => setSensors([...sensors, { name: `sensor${sensors.length + 1}`, mean: 10, variance: 4, available: true }])}>Add sensor</Btn></div>
          <Card title="Optional Gaussian prior">
            <label className="mb-2 flex items-center gap-2 text-sm"><input type="checkbox" checked={usePrior} onChange={(e) => setUsePrior(e.target.checked)} />Use prior N(m₀, v₀)</label>
            {usePrior && <div className="grid grid-cols-2 gap-3"><Field label="m₀"><input aria-label="Prior mean" type="number" step="0.5" value={prior.mean} onChange={(e) => setPrior({ ...prior, mean: +e.target.value })} className="w-full rounded-md border border-ink-600 bg-ink-900 px-2 py-1 text-sm" /></Field><Field label="v₀"><input aria-label="Prior variance" type="number" min={0.1} step="0.5" value={prior.variance} onChange={(e) => setPrior({ ...prior, variance: Math.max(0.1, +e.target.value) })} className="w-full rounded-md border border-ink-600 bg-ink-900 px-2 py-1 text-sm" /></Field></div>}
          </Card>
        </div>
        <div className="space-y-4">
          {out.error && <ErrorBox error={out.error} retry={out.reload} />}
          {out.loading && !out.data ? <Spinner /> : r && (<>
            {!r.defined ? (
              <Banner tone="bad"><div className="font-semibold">No observations available</div>{r.note} The posterior is improper, so AERIS reports no estimate rather than inventing one. Enable a sensor or add a prior.</Banner>
            ) : (
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4" data-testid="fusion-result">
                {[['Fused mean', fmt(r.mean, 3)], ['Fused variance', fmt(r.variance, 3)], ['Fused std', fmt(Math.sqrt(r.variance!), 3)], ['Total precision', fmt(r.precision, 3)]].map(([l, v]) => (
                  <div key={l} className="rounded-lg border border-ink-700 bg-ink-800 px-4 py-3"><div className="text-xs uppercase tracking-wider text-slate2-400">{l}</div><div className="mt-1 text-2xl font-semibold">{v}</div></div>))}
              </div>)}
            <Card title="Probability densities: individual sensors vs combined">
              {traces.length === 0 ? <div className="p-6 text-center text-sm text-slate2-400">Nothing to plot: no sensor is available and no prior is set.</div> :
                <Chart label="Gaussian densities" height={340} data={traces} layout={{ xaxis: { title: { text: 'θ (latent quantity)' } }, yaxis: { title: { text: 'density' } } }} />}
            </Card>
            {r.defined && <Card title="Contribution weights  w_i = τ_i / Στ"><div className="space-y-2">{Object.entries(r.weights).map(([k, w]) => (
              <div key={k}><div className="flex justify-between text-sm"><span>{k}</span><span className="tabular-nums">{(w * 100).toFixed(1)} %</span></div><div className="h-2 rounded bg-ink-700"><div className="h-2 rounded bg-steel-500" style={{ width: `${w * 100}%` }} /></div></div>))}
              {r.excluded.length > 0 && <div className="text-xs text-slate2-400">Excluded (unavailable, not zero-filled): {r.excluded.join(', ')}</div>}</div></Card>}
          </>)}
          <Card title="Monte-Carlo check (synthetic)">
            <div className="mb-3 grid grid-cols-2 gap-3 md:grid-cols-3">
              <Field label="True θ"><input aria-label="True value" type="number" step="0.5" value={truth} onChange={(e) => setTruth(+e.target.value)} className="w-full rounded-md border border-ink-600 bg-ink-900 px-2 py-1 text-sm" /></Field>
              <Field label="Trials"><select aria-label="Trials" value={trials} onChange={(e) => setTrials(+e.target.value)} className="w-full rounded-md border border-ink-600 bg-ink-900 px-2 py-1.5 text-sm">{[1000, 5000, 20000, 100000].map((n) => <option key={n}>{n}</option>)}</select></Field>
              <div className="flex items-end"><Btn onClick={runSim} disabled={simBusy}>{simBusy ? 'Simulating…' : 'Run simulation'}</Btn></div>
            </div>
            <ErrorBox error={simErr} />
            {sim && (sim.defined === false ? <Banner tone="bad">{sim.note}</Banner> : (
              <div data-testid="sim-result" className="text-sm">
                <table className="w-full"><thead className="text-xs uppercase text-slate2-400"><tr><th className="text-left">Estimator</th><th className="text-right">Empirical var</th><th className="text-right">Theoretical var</th></tr></thead><tbody>
                  {sensors.map((s, i) => s.available && <tr key={i} className="border-t border-ink-700"><td className="py-1">{s.name}</td><td className="text-right tabular-nums">{fmt(sim.individual_empirical_variance![i], 3)}</td><td className="text-right tabular-nums">{fmt(sim.individual_theoretical_variance![i], 3)}</td></tr>)}
                  <tr className="border-t border-ink-600 font-semibold"><td className="py-1">fused</td><td className="text-right tabular-nums">{fmt(sim.empirical_variance, 3)}</td><td className="text-right tabular-nums">{fmt(sim.theoretical_variance, 3)}</td></tr></tbody></table>
                <p className="mt-2 text-xs text-slate2-400">With independent noise the fused variance is lower than every individual variance, and the empirical value matches 1/Στ_i up to Monte-Carlo error ({sim.n_trials.toLocaleString()} draws).</p>
              </div>))}
          </Card>
          <Card title="Assumptions behind this demonstration"><ul className="list-disc space-y-1 pl-5 text-sm text-slate2-300">{(out.data?.assumptions ?? []).map((a) => <li key={a}>{a}</li>)}</ul></Card>
        </div>
      </div>
    </div>
  )
}
