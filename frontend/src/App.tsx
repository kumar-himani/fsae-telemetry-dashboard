import { useState } from 'react'
import { api } from './api/client'
import { AlertsPanel } from './components/AlertsPanel'
import { SegmentHeatmap } from './components/SegmentHeatmap'
import type { HeatmapFocus } from './components/SegmentHeatmap'
import { SummaryCards } from './components/SummaryCards'
import { TemperatureChart } from './components/TemperatureChart'
import { useApi } from './hooks/useApi'

function App() {
  const summary = useApi(api.summary)
  // Every 5th sample is plenty for a 25-minute chart and keeps the page fast
  const temperatures = useApi(() => api.temperatures(5))
  const sensors = useApi(api.sensors)
  const alerts = useApi(api.alerts)
  const [heatmapFocus, setHeatmapFocus] = useState<HeatmapFocus | null>(null)

  const viewInHeatmap = (time_s: number) => {
    setHeatmapFocus({ time_s, id: Date.now() })
    document.getElementById('heatmap')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  const error = [summary, temperatures, sensors, alerts]
    .map((state) => (state.status === 'error' ? state.message : null))
    .find(Boolean)

  return (
    <main className="page">
      <header>
        <h1>FSAE Accumulator Telemetry</h1>
        <p className="muted">
          Battery temperatures from a simulated Formula SAE Electric endurance run.
        </p>
      </header>

      {error && <div className="error" role="alert">{error}</div>}

      {summary.status === 'loading' && <p className="muted">Loading run summary...</p>}
      {summary.status === 'success' && <SummaryCards summary={summary.data} />}

      {temperatures.status === 'loading' && <p className="muted">Loading temperatures...</p>}
      {temperatures.status === 'success' && <TemperatureChart temperatures={temperatures.data} />}
      {temperatures.status === 'success' && sensors.status === 'success' && (
        <SegmentHeatmap temperatures={temperatures.data} sensorHealth={sensors.data} focus={heatmapFocus} />
      )}
      {alerts.status === 'success' && <AlertsPanel alerts={alerts.data} onViewInHeatmap={viewInHeatmap} />}
    </main>
  )
}

export default App
