// TypeScript versions of the backend's response models (see backend/app/main.py).
// If the backend changes a field, update it here too and the compiler will point out
// every place in the frontend that needs to change.

export type Health = {
  status: string
  sample_data_available: boolean
}

export type Summary = {
  duration_s: number
  peak_temp_c: number
  peak_sensor: string
  peak_segment: number
  peak_time_s: number
  margin_to_limit_c: number
  time_above_warning_s: number
  segment_peaks_c: Record<string, number>
  max_current_a: number
  min_pack_voltage_v: number
  soc_start_pct: number
  soc_end_pct: number
  healthy_sensors: number
  noisy_sensors: number
  faulty_sensors: number
}

export type AlertLevel = 'critical' | 'warning' | 'sensor'

export type Alert = {
  level: AlertLevel
  sensor: string
  segment: number
  start_s: number
  end_s: number
  peak_c: number | null
  message: string
}

export type SensorStatus = 'ok' | 'noisy' | 'faulty'

export type SensorHealth = {
  name: string
  segment: number
  status: SensorStatus
  out_of_range: number
  spikes: number
  stuck: number
  valid_fraction: number
}

// Removed or missing readings come back as null
export type Temperatures = {
  time_s: number[]
  current_a: (number | null)[]
  soc_pct: (number | null)[]
  pack_max_c: (number | null)[]
  pack_avg_c: (number | null)[]
  pack_min_c: (number | null)[]
  sensors: Record<string, (number | null)[]>
  limit_c: number
  warning_c: number
}

export type RunInfo = {
  name: string
  sample_count: number
  duration_s: number
  sample_interval_s: number
  segments: { segment: number; sensors: string[] }[]
  warnings: string[]
}

// Everything the dashboard shows, returned in one response
export type Analysis = {
  run: RunInfo
  summary: Summary
  alerts: Alert[]
  sensors: SensorHealth[]
  temperatures: Temperatures
}
