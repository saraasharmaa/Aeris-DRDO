import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { ApiError } from '../api'

export function useAsync<T>(fn: () => Promise<T>, deps: unknown[]): { data: T | null; error: ApiError | null; loading: boolean; reload: () => void } {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<ApiError | null>(null)
  const [loading, setLoading] = useState(true)
  const [tick, setTick] = useState(0)
  const reload = useCallback(() => setTick((t) => t + 1), [])
  useEffect(() => {
    let live = true
    setLoading(true)
    fn().then((d) => { if (live) { setData(d); setError(null) } })
      .catch((e) => { if (live) setError(e instanceof ApiError ? e : new ApiError(0, { code: 'client_error', message: String(e) })) })
      .finally(() => { if (live) setLoading(false) })
    return () => { live = false }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, tick])
  return { data, error, loading, reload }
}

export function usePoll(fn: () => void, ms: number, active: boolean) {
  const ref = useRef(fn)
  ref.current = fn
  useEffect(() => {
    if (!active) return
    const t = setInterval(() => ref.current(), ms)
    return () => clearInterval(t)
  }, [ms, active])
}

export function useDebounced<T>(v: T, ms = 250): T {
  const [d, setD] = useState(v)
  useEffect(() => { const t = setTimeout(() => setD(v), ms); return () => clearTimeout(t) }, [v, ms])
  return d
}

export const Card = ({ title, children, right, className = '' }: { title?: ReactNode; children: ReactNode; right?: ReactNode; className?: string }) => (
  <section className={`rounded-xl border border-ink-700 bg-ink-850 ${className}`}>
    {title && (
      <header className="flex items-center justify-between border-b border-ink-700 px-4 py-2.5">
        <h3 className="text-sm font-semibold tracking-wide text-steel-300">{title}</h3>{right}
      </header>
    )}
    <div className="p-4">{children}</div>
  </section>
)

export const Stat = ({ label, value, sub }: { label: string; value: ReactNode; sub?: ReactNode }) => (
  <div className="rounded-lg border border-ink-700 bg-ink-800 px-4 py-3">
    <div className="text-xs uppercase tracking-wider text-slate2-400">{label}</div>
    <div className="mt-1 text-2xl font-semibold text-slate-100">{value}</div>
    {sub && <div className="mt-0.5 text-xs text-slate2-400">{sub}</div>}
  </div>
)

const tones: Record<string, string> = {
  ok: 'bg-ok/15 text-ok border-ok/30', warn: 'bg-warn/15 text-warn border-warn/30', bad: 'bg-bad/15 text-bad border-bad/30',
  info: 'bg-steel-500/15 text-steel-300 border-steel-500/30', mute: 'bg-ink-700 text-slate2-300 border-ink-600',
}
export const Badge = ({ tone = 'mute', children }: { tone?: keyof typeof tones | string; children: ReactNode }) => (
  <span className={`inline-flex items-center rounded border px-2 py-0.5 text-xs font-medium ${tones[tone] ?? tones.mute}`}>{children}</span>
)
export const statusTone = (s: string) => ({ completed: 'ok', running: 'info', queued: 'info', failed: 'bad', interrupted: 'warn', exploratory: 'warn', not_executed: 'bad' } as Record<string, string>)[s] ?? 'mute'

export const Spinner = ({ label = 'Loading…' }: { label?: string }) => (
  <div role="status" className="flex items-center gap-3 p-6 text-sm text-slate2-400">
    <span className="h-4 w-4 animate-spin rounded-full border-2 border-steel-500 border-t-transparent" />{label}
  </div>
)

export const EmptyState = ({ title, hint, action }: { title: string; hint?: ReactNode; action?: ReactNode }) => (
  <div className="flex flex-col items-center gap-2 rounded-lg border border-dashed border-ink-600 p-8 text-center">
    <div className="text-sm font-medium text-slate-200">{title}</div>
    {hint && <div className="max-w-md text-sm text-slate2-400">{hint}</div>}
    {action}
  </div>
)

export const ErrorBox = ({ error, retry }: { error: ApiError | Error | null; retry?: () => void }) => {
  if (!error) return null
  const e = error as ApiError
  return (
    <div role="alert" className="rounded-lg border border-bad/40 bg-bad/10 p-4 text-sm">
      <div className="font-semibold text-bad">{e.code ?? 'error'}{e.status ? ` · HTTP ${e.status}` : ''}</div>
      <div className="mt-1 text-slate-200">{error.message}</div>
      {e.details !== undefined && e.details !== null && (
        <pre className="mt-2 max-h-40 overflow-auto rounded bg-ink-900 p-2 text-xs text-slate2-300">{JSON.stringify(e.details, null, 2)}</pre>
      )}
      {retry && <button onClick={retry} className="mt-3 rounded border border-bad/40 px-3 py-1 text-xs text-bad hover:bg-bad/10">Retry</button>}
    </div>
  )
}

export const Btn = ({ children, onClick, disabled, variant = 'primary', type = 'button', title }: {
  children: ReactNode; onClick?: () => void; disabled?: boolean; variant?: 'primary' | 'ghost' | 'danger'; type?: 'button' | 'submit'; title?: string
}) => {
  const v = { primary: 'bg-steel-600 hover:bg-steel-500 text-white', ghost: 'border border-ink-600 text-slate-200 hover:bg-ink-700', danger: 'border border-bad/40 text-bad hover:bg-bad/10' }[variant]
  return <button type={type} title={title} disabled={disabled} onClick={onClick} className={`rounded-md px-3 py-1.5 text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-40 ${v}`}>{children}</button>
}

export const Field = ({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) => (
  <label className="block text-sm">
    <span className="mb-1 block text-xs font-medium uppercase tracking-wide text-slate2-400">{label}</span>
    {children}
    {hint && <span className="mt-1 block text-xs text-slate2-500">{hint}</span>}
  </label>
)
export const inputCls = 'w-full rounded-md border border-ink-600 bg-ink-900 px-2.5 py-1.5 text-sm text-slate-100 outline-none focus:border-steel-500'

export const Select = ({ value, onChange, options, label }: { value: string; onChange: (v: string) => void; options: { value: string; label: string }[]; label?: string }) => (
  <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} className={inputCls}>
    {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
  </select>
)

export const fmt = (v: number | null | undefined, d = 3) => (v === null || v === undefined || !Number.isFinite(v) ? '—' : v.toFixed(d))
export const fmtInt = (v: number | null | undefined) => (v === null || v === undefined ? '—' : v.toLocaleString())

export interface Col<T> { key: string; header: string; render?: (r: T) => ReactNode; value?: (r: T) => string | number | null; align?: 'right' }
export function DataTable<T>({ rows, cols, rowKey, search = true, onRow, pageSize = 15, empty }: {
  rows: T[]; cols: Col<T>[]; rowKey: (r: T) => string; search?: boolean; onRow?: (r: T) => void; pageSize?: number; empty?: ReactNode
}) {
  const [q, setQ] = useState('')
  const [sort, setSort] = useState<{ key: string; dir: 1 | -1 } | null>(null)
  const [page, setPage] = useState(0)
  const val = (c: Col<T>, r: T) => (c.value ? c.value(r) : ((r as Record<string, unknown>)[c.key] as string | number | null))
  const filtered = useMemo(() => {
    let out = rows
    if (q) {
      const ql = q.toLowerCase()
      out = out.filter((r) => cols.some((c) => String(val(c, r) ?? '').toLowerCase().includes(ql)))
    }
    if (sort) {
      const c = cols.find((x) => x.key === sort.key)
      if (c) out = [...out].sort((a, b) => { const x = val(c, a), y = val(c, b); return (x === y ? 0 : (x ?? '') > (y ?? '') ? 1 : -1) * sort.dir })
    }
    return out
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows, q, sort])
  const pages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const cur = Math.min(page, pages - 1)
  const slice = filtered.slice(cur * pageSize, (cur + 1) * pageSize)
  return (
    <div>
      {search && <input aria-label="Search table" placeholder="Search…" value={q} onChange={(e) => { setQ(e.target.value); setPage(0) }} className={`${inputCls} mb-3 max-w-xs`} />}
      <div className="overflow-x-auto rounded-lg border border-ink-700">
        <table className="w-full text-left text-sm">
          <thead className="bg-ink-800 text-xs uppercase tracking-wide text-slate2-400">
            <tr>{cols.map((c) => (
              <th key={c.key} className={`cursor-pointer select-none px-3 py-2 ${c.align === 'right' ? 'text-right' : ''}`}
                onClick={() => setSort((s) => (s?.key === c.key ? { key: c.key, dir: (s.dir * -1) as 1 | -1 } : { key: c.key, dir: 1 }))}>
                {c.header}{sort?.key === c.key ? (sort.dir === 1 ? ' ▲' : ' ▼') : ''}
              </th>))}</tr>
          </thead>
          <tbody>
            {slice.map((r) => (
              <tr key={rowKey(r)} onClick={onRow ? () => onRow(r) : undefined} className={`border-t border-ink-700 ${onRow ? 'cursor-pointer hover:bg-ink-800' : ''}`}>
                {cols.map((c) => <td key={c.key} className={`px-3 py-2 ${c.align === 'right' ? 'text-right tabular-nums' : ''}`}>{c.render ? c.render(r) : String(val(c, r) ?? '—')}</td>)}
              </tr>))}
            {slice.length === 0 && <tr><td colSpan={cols.length} className="px-3 py-6 text-center text-slate2-400">{empty ?? 'No matching rows'}</td></tr>}
          </tbody>
        </table>
      </div>
      <div className="mt-2 flex items-center justify-between text-xs text-slate2-400">
        <span>{filtered.length.toLocaleString()} rows</span>
        <span className="flex items-center gap-2">
          <Btn variant="ghost" disabled={cur === 0} onClick={() => setPage(cur - 1)}>Prev</Btn>
          <span>{cur + 1} / {pages}</span>
          <Btn variant="ghost" disabled={cur >= pages - 1} onClick={() => setPage(cur + 1)}>Next</Btn>
        </span>
      </div>
    </div>
  )
}

export const PageHeader = ({ title, subtitle, right }: { title: string; subtitle?: ReactNode; right?: ReactNode }) => (
  <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
    <div><h1 className="text-xl font-semibold text-slate-50">{title}</h1>{subtitle && <p className="mt-1 max-w-3xl text-sm text-slate2-400">{subtitle}</p>}</div>{right}
  </div>
)

export const Banner = ({ tone = 'warn', children }: { tone?: 'warn' | 'info' | 'bad'; children: ReactNode }) => (
  <div className={`mb-4 rounded-lg border px-4 py-3 text-sm ${tones[tone]}`}>{children}</div>
)
