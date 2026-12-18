import { useState } from 'react'
import { ApiError, api } from './api/client'
import { withRetry } from './api/retry'
import type { Analysis } from './api/types'
import { AlertsPanel } from './components/AlertsPanel'
import { SegmentHeatmap } from './components/SegmentHeatmap'
import type { HeatmapFocus } from './components/SegmentHeatmap'
import { SummaryCards } from './components/SummaryCards'
import { TemperatureChart } from './components/TemperatureChart'
import { UploadPanel } from './components/UploadPanel'
import type { UploadState } from './components/UploadPanel'
import { useApi } from './hooks/useApi'

// The deployed backend sleeps when idle, so keep trying while it wakes up.
// While developing, fail right away so a stopped backend is obvious.
const loadSample = (onRetry: () => void) =>
  import.meta.env.PROD ? withRetry(api.sampleAnalysis, { onRetry }) : api.sampleAnalysis()

function App() {
  const sample = useApi(loadSample)
  const [upload, setUpload] = useState<UploadState>({ status: 'idle' })
  const [uploaded, setUploaded] = useState<Analysis | null>(null)
  const [heatmapFocus, setHeatmapFocus] = useState<HeatmapFocus | null>(null)

  const analyzeFile = async (file: File) => {
    setUpload({ status: 'loading', fileName: file.name })
    try {
      const analysis = await api.analyzeFile(file)
      setUploaded(analysis)
      setHeatmapFocus(null)
      setUpload({ status: 'success', fileName: file.name, fileSize: file.size })
    } catch (error) {
      setUpload({
        status: 'error',
        fileName: file.name,
        message: error instanceof Error ? error.message : 'Something went wrong.',
        problems: error instanceof ApiError ? error.problems : [],
      })
    }
  }

  const showSample = () => {
    setUploaded(null)
    setHeatmapFocus(null)
    setUpload({ status: 'idle' })
  }

  const viewInHeatmap = (time_s: number) => {
    setHeatmapFocus({ time_s, id: Date.now() })
    document.getElementById('heatmap')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  // Show the uploaded run if there is one, otherwise the sample
  const analysis = uploaded ?? (sample.status === 'success' ? sample.data : null)

  return (
    <main className="page">
      <header>
        <h1>FSAE Accumulator Telemetry</h1>
        <p className="muted">
          Battery temperatures from a Formula SAE Electric endurance run. The sample run is simulated.
        </p>
      </header>

      <UploadPanel state={upload} run={analysis?.run ?? null} onFile={analyzeFile} onUseSample={showSample} />

      {!uploaded && sample.status === 'loading' && (
        <p className="muted loading" role="status">
          {sample.retrying
            ? 'Waking up the server. The free backend sleeps when nobody has used it for a while, so this can take up to a minute...'
            : 'Loading the sample run...'}
        </p>
      )}
      {!uploaded && sample.status === 'error' && <div className="error" role="alert">{sample.message}</div>}

      {analysis && (
        // The key resets each panel (like the heatmap slider) when a different run is shown
        <div key={analysis.run.name}>
          {analysis.run.warnings.map((warning) => (
            <p key={warning} className="muted">⚠ {warning}</p>
          ))}
          <SummaryCards summary={analysis.summary} />
          <TemperatureChart temperatures={analysis.temperatures} />
          <SegmentHeatmap
            temperatures={analysis.temperatures}
            sensorHealth={analysis.sensors}
            focus={heatmapFocus}
          />
          <AlertsPanel alerts={analysis.alerts} onViewInHeatmap={viewInHeatmap} />
        </div>
      )}
    </main>
  )
}

export default App
