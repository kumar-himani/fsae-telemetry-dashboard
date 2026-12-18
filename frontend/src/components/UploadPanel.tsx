import { useRef, useState } from 'react'
import type { DragEvent } from 'react'
import { SAMPLE_CSV_URL } from '../api/client'
import type { RunInfo } from '../api/types'
import { describeRun, formatFileSize } from '../format'

export type UploadState =
  | { status: 'idle' }
  | { status: 'loading'; fileName: string }
  | { status: 'error'; fileName: string; message: string; problems: string[] }
  | { status: 'success'; fileName: string; fileSize: number }

type Props = {
  state: UploadState
  /** The run being shown (sample or uploaded), once it has loaded */
  run: RunInfo | null
  onFile: (file: File) => void
  onUseSample: () => void
}

export function UploadPanel({ state, run, onFile, onUseSample }: Props) {
  const inputRef = useRef<HTMLInputElement>(null)
  const [dragging, setDragging] = useState(false)

  const handleDrop = (event: DragEvent) => {
    event.preventDefault()
    setDragging(false)
    const file = event.dataTransfer.files[0]
    if (file) onFile(file)
  }

  return (
    <section className="panel upload">
      <div
        className={`dropzone ${dragging ? 'dragging' : ''}`}
        onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
        onDragLeave={() => setDragging(false)}
        onDrop={handleDrop}
      >
        <div>
          <strong>
            {state.status === 'success' ? `Showing ${state.fileName}` : 'Showing the sample endurance run'}
          </strong>
          {run && (
            <div className="run-details">
              {state.status === 'success' && `${formatFileSize(state.fileSize)} · `}
              {describeRun(run)}
            </div>
          )}
          <div className="muted">
            Drop your own telemetry CSV here to analyze it. Files are processed in memory and never saved.{' '}
            <a href={SAMPLE_CSV_URL} download>Download the sample</a> to see the format.
          </div>
        </div>
        <div className="upload-actions">
          <button type="button" onClick={() => inputRef.current?.click()} disabled={state.status === 'loading'}>
            {state.status === 'loading' ? 'Analyzing...' : 'Choose CSV'}
          </button>
          {state.status === 'success' && (
            <button type="button" onClick={onUseSample}>Back to sample</button>
          )}
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".csv,text/csv"
          hidden
          onChange={(e) => {
            const file = e.target.files?.[0]
            if (file) onFile(file)
            e.target.value = '' // lets the same file be chosen again after fixing it
          }}
        />
      </div>

      {state.status === 'error' && (
        <div className="error" role="alert">
          <strong>{state.fileName}: {state.message}</strong>
          {state.problems.length > 0 && (
            <ul>
              {state.problems.map((problem) => <li key={problem}>{problem}</li>)}
            </ul>
          )}
        </div>
      )}
    </section>
  )
}
