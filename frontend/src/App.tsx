import { NavLink, Route, Routes } from 'react-router-dom'
import { useState } from 'react'
import Overview from './pages/Overview'
import DatasetExplorer from './pages/DatasetExplorer'
import SensorExplorer from './pages/SensorExplorer'
import BayesLab from './pages/BayesLab'
import ExperimentManager from './pages/ExperimentManager'
import ModelRegistry from './pages/ModelRegistry'
import EvaluationCentre from './pages/EvaluationCentre'
import Documentation from './pages/Documentation'
import SettingsPage from './pages/Settings'

const NAV = [
  ['/', 'Research Overview'], ['/dataset', 'Dataset Explorer'], ['/sensors', 'Sensor Data Explorer'], ['/bayes', 'Bayesian Laboratory'],
  ['/experiments', 'Experiment Manager'], ['/models', 'Model Registry'], ['/evaluation', 'Evaluation Centre'],
  ['/docs', 'Technical Documentation'], ['/settings', 'System Settings'],
] as const

export default function App() {
  const [open, setOpen] = useState(false)
  return (
    <div className="flex h-full">
      <aside className={`${open ? 'translate-x-0' : '-translate-x-full'} fixed inset-y-0 z-30 w-64 shrink-0 border-r border-ink-700 bg-ink-950 transition-transform md:static md:translate-x-0`}>
        <div className="border-b border-ink-700 px-5 py-4">
          <div className="text-lg font-semibold tracking-[0.25em] text-steel-300">AERIS</div>
          <div className="mt-0.5 text-[11px] leading-snug text-slate2-500">Bayesian multimodal perception<br />research workstation · offline</div>
        </div>
        <nav className="flex flex-col gap-0.5 p-3" aria-label="Primary">
          {NAV.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === '/'} onClick={() => setOpen(false)}
              className={({ isActive }) => `rounded-md px-3 py-2 text-sm ${isActive ? 'bg-steel-600/25 text-steel-300' : 'text-slate2-300 hover:bg-ink-800'}`}>{label}</NavLink>
          ))}
        </nav>
        <div className="absolute inset-x-0 bottom-0 border-t border-ink-700 p-3 text-[11px] text-slate2-500">Civilian research use only. No targeting, surveillance operations or aircraft control.</div>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex items-center gap-3 border-b border-ink-700 bg-ink-950 px-4 py-2 md:hidden">
          <button aria-label="Toggle navigation" onClick={() => setOpen(!open)} className="rounded border border-ink-600 px-2 py-1 text-sm">☰</button>
          <span className="font-semibold tracking-widest text-steel-300">AERIS</span>
        </div>
        <main className="min-w-0 flex-1 overflow-y-auto p-4 md:p-6">
          <Routes>
            <Route path="/" element={<Overview />} />
            <Route path="/dataset" element={<DatasetExplorer />} />
            <Route path="/sensors" element={<SensorExplorer />} />
            <Route path="/bayes" element={<BayesLab />} />
            <Route path="/experiments" element={<ExperimentManager />} />
            <Route path="/models" element={<ModelRegistry />} />
            <Route path="/evaluation" element={<EvaluationCentre />} />
            <Route path="/docs" element={<Documentation />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<div className="text-slate2-400">Page not found.</div>} />
          </Routes>
        </main>
      </div>
    </div>
  )
}
