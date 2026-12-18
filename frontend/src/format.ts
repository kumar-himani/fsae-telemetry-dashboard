// Small formatting helpers shared by the components.

export function formatDuration(seconds: number): string {
  const total = Math.round(seconds)
  const minutes = Math.floor(total / 60)
  const secs = total % 60
  return `${minutes}:${secs.toString().padStart(2, '0')}`
}

// 812 → "812 B", 153600 → "150 KB", 5242880 → "5.0 MB"
export function formatFileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${Math.round(bytes / 1024)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

// One line describing a run, like "1,501 samples · 25:00 long · 24 sensors in 6 segments"
export function describeRun(run: { sample_count: number; duration_s: number; segments: { sensors: string[] }[] }): string {
  const sensors = run.segments.reduce((total, segment) => total + segment.sensors.length, 0)
  const segments = run.segments.length
  return [
    `${run.sample_count.toLocaleString('en-US')} samples`,
    `${formatDuration(run.duration_s)} long`,
    `${sensors} sensor${sensors === 1 ? '' : 's'} in ${segments} segment${segments === 1 ? '' : 's'}`,
  ].join(' · ')
}

export function formatTemp(celsius: number | null | undefined): string {
  return celsius == null ? '–' : `${celsius.toFixed(1)} °C`
}

// Turns the backend's parallel arrays into one object per sample, which is the shape
// chart libraries expect: [{ time, max, avg, min }, ...]
export function toChartRows(
  time: number[],
  series: Record<string, (number | null)[]>,
): Array<Record<string, number | null>> {
  return time.map((t, i) => {
    const row: Record<string, number | null> = { time: t }
    for (const [key, values] of Object.entries(series)) {
      row[key] = values[i] ?? null
    }
    return row
  })
}
