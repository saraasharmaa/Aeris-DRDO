export interface ApiErrorBody { code: string; message: string; details?: unknown }

export class ApiError extends Error {
  status: number
  code: string
  details?: unknown
  constructor(status: number, body: ApiErrorBody) {
    super(body.message)
    this.status = status
    this.code = body.code
    this.details = body.details
  }
}

async function req<T>(method: string, url: string, body?: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch('/api' + url, {
      method,
      headers: body !== undefined ? { 'Content-Type': 'application/json' } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    })
  } catch {
    throw new ApiError(0, { code: 'network_error', message: 'Cannot reach the AERIS backend. Is it running on port 8000?' })
  }
  if (!res.ok) {
    let eb: ApiErrorBody = { code: `http_${res.status}`, message: res.statusText }
    try {
      const j = await res.json()
      if (j?.error) eb = j.error
    } catch { /* non-JSON error */ }
    throw new ApiError(res.status, eb)
  }
  return (await res.json()) as T
}

export const api = {
  get: <T,>(url: string) => req<T>('GET', url),
  post: <T,>(url: string, body?: unknown) => req<T>('POST', url, body ?? {}),
  put: <T,>(url: string, body: unknown) => req<T>('PUT', url, body),
  del: <T,>(url: string) => req<T>('DELETE', url),
}

export const qs = (o: Record<string, string | number | boolean | undefined>) =>
  Object.entries(o).filter(([, v]) => v !== undefined && v !== '' && v !== false).map(([k, v]) => `${k}=${encodeURIComponent(String(v))}`).join('&')

// ---- shared types ----
export interface SplitStats {
  split: string; modality: 'rgb' | 'thermal'; role: string; kind: string
  n_images: number; n_annotations: number; n_videos: number
  categories: Record<string, number>; resolutions: Record<string, number>
  hours: Record<string, number>; scene: Record<string, number>; weather: Record<string, number>; occluded: Record<string, number>
  annotations_per_image: { mean: number; median: number; max: number; zero_annotation_images: number; hist: number[] }
  raw_tiff_files: number
  integrity: { checked_images: number; deep_decode: boolean; ok: boolean; counts: Record<string, number>; problems_sample: Record<string, unknown>[] }
}
export interface PairMatch { rgb_video: string; thermal_video: string; frames: number; frame_start: number; frame_end: number; count_correlation: number | null }
export interface Pairing {
  video_id_overlap: Record<string, { rgb_videos: number; thermal_videos: number; shared_video_ids: number }>
  test_video_signature_matches: PairMatch[]; conclusion: string
}
export interface DatasetSummary {
  indexed: boolean; indexed_at: string | null; splits: Record<string, SplitStats>; pairing: Pairing | null
  discovery: Record<string, { path: string; exists: boolean; has_coco: boolean; has_raw_tiff: boolean; modality: string; role: string }>
  job: { state: string; current: string | null; error: string | null; started: string | null; finished: string | null }
  provenance: Record<string, string>
}
export interface ImageRow {
  split: string; image_id: number; file_name: string; width: number; height: number; video_id: string
  hours: string | null; scene: string | null; weather: string | null; n_annotations: number; n_density: number; ok: number
}
export interface Experiment {
  id: string; name: string; status: string; config: Record<string, unknown>; created_at: string; started_at: string | null
  finished_at: string | null; error: string | null; device: string | null; duration_s: number | null; n_results: number; mlflow_run_id: string | null
}
export interface ModelRow {
  id: string; experiment_id: string | null; name: string; version: string; modality: string | null; loss: string | null
  architecture: string | null; params: number | null; source: string; created_at: string; notes: string | null; n_results: number
  experiment_name?: string | null
}
export interface ResultRow {
  id: string; experiment_id: string | null; model_id: string | null; title: string; source: string; verified: boolean
  dataset_split: string; task: string; created_at: string; metrics: Record<string, number>; config: Record<string, unknown>
  model_version: string | null; provenance: string | null
  curves?: Curves | null
}
export interface Curves {
  interval_levels?: number[]; interval_observed?: number[]
  sigma_hist?: { counts: number[]; edges: number[] } | null
  scatter?: { y: number[]; mu: number[]; sigma: number[] }
  reliability?: { conf: number; acc: number; count: number }[] | null
  latency?: Record<string, { median_ms: number; p95_ms: number }> | Record<string, number> | null
}
