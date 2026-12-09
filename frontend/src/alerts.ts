import type { Alert, AlertLevel } from './api/types'

export type AlertFilter = 'all' | 'temperature' | 'sensor'

export const LEVEL_LABELS: Record<AlertLevel, string> = {
  critical: 'Over limit',
  warning: 'Near limit',
  sensor: 'Sensor issue',
}

export function matchesFilter(alert: Alert, filter: AlertFilter): boolean {
  if (filter === 'all') return true
  if (filter === 'sensor') return alert.level === 'sensor'
  return alert.level === 'critical' || alert.level === 'warning'
}

export function countByFilter(alerts: Alert[]): Record<AlertFilter, number> {
  return {
    all: alerts.length,
    temperature: alerts.filter((a) => matchesFilter(a, 'temperature')).length,
    sensor: alerts.filter((a) => matchesFilter(a, 'sensor')).length,
  }
}

// Find the sample closest to a given time, for jumping the heatmap to an alert.
export function nearestIndex(times: number[], target: number): number {
  let best = 0
  for (let i = 1; i < times.length; i++) {
    if (Math.abs(times[i] - target) < Math.abs(times[best] - target)) best = i
  }
  return best
}
