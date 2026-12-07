import Plotly from 'plotly.js-basic-dist-min'
import createPlotlyComponent from 'react-plotly.js/factory'
import type { Data, Layout } from 'plotly.js-basic-dist-min'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const Plot = createPlotlyComponent(Plotly as any)

export const PALETTE = ['#7f9fd6', '#5fb49c', '#d4a45a', '#c96a6a', '#a68fd0', '#6fb3c9', '#b0b86a']

export function Chart({ data, layout, height = 300, label }: { data: Data[]; layout?: Partial<Layout>; height?: number; label: string }) {
  const base: Partial<Layout> = {
    paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: '#a9b7d0', family: 'Inter, system-ui, sans-serif', size: 12 },
    margin: { l: 52, r: 16, t: 28, b: 44 },
    xaxis: { gridcolor: '#1b2a45', zerolinecolor: '#27395a' }, yaxis: { gridcolor: '#1b2a45', zerolinecolor: '#27395a' },
    legend: { orientation: 'h', y: -0.25 }, colorway: PALETTE, autosize: true,
  }
  const merged: Partial<Layout> = {
    ...base, ...layout,
    xaxis: { ...base.xaxis, ...(layout?.xaxis ?? {}) }, yaxis: { ...base.yaxis, ...(layout?.yaxis ?? {}) },
  }
  return (
    <div role="img" aria-label={label} data-testid="chart">
      <Plot data={data} layout={merged} config={{ displayModeBar: false, responsive: true }} style={{ width: '100%', height }} useResizeHandler />
    </div>
  )
}
