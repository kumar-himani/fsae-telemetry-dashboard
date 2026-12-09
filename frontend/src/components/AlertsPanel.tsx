import { useState } from 'react'
import { LEVEL_LABELS, countByFilter, matchesFilter } from '../alerts'
import type { AlertFilter } from '../alerts'
import { formatDuration } from '../format'
import type { Alert } from '../api/types'

type Props = {
  alerts: Alert[]
  onViewInHeatmap: (time_s: number) => void
}

const FILTERS: { value: AlertFilter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'temperature', label: 'Temperature' },
  { value: 'sensor', label: 'Sensors' },
]

export function AlertsPanel({ alerts, onViewInHeatmap }: Props) {
  const [filter, setFilter] = useState<AlertFilter>('all')
  const counts = countByFilter(alerts)
  const visible = alerts.filter((a) => matchesFilter(a, filter))

  return (
    <section className="panel">
      <h2>Alerts</h2>
      <p className="muted">
        Sensors that reached 55 °C (warning) or 60 °C (over the limit), and sensors whose data looked wrong.
      </p>

      <div className="filter-chips" role="group" aria-label="Filter alerts">
        {FILTERS.map(({ value, label }) => (
          <button
            key={value}
            type="button"
            className={filter === value ? 'chip active' : 'chip'}
            aria-pressed={filter === value}
            onClick={() => setFilter(value)}
          >
            {label} <span className="chip-count">{counts[value]}</span>
          </button>
        ))}
      </div>

      {visible.length === 0 ? (
        <p className="muted">No alerts here. Nice.</p>
      ) : (
        <ul className="alert-list">
          {visible.map((alert) => (
            <li key={`${alert.level}-${alert.sensor}-${alert.start_s}`} className={`alert-item ${alert.level}`}>
              <span className={`badge ${alert.level}`}>{LEVEL_LABELS[alert.level]}</span>
              <div className="alert-body">
                <div>{alert.message}</div>
                <div className="muted alert-meta">
                  Segment {alert.segment} · {formatDuration(alert.start_s)} to {formatDuration(alert.end_s)}
                </div>
              </div>
              <button type="button" onClick={() => onViewInHeatmap(alert.start_s)}>
                View in heatmap
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
