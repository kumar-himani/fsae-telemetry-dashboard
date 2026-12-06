// Small formatting helpers shared by the components.

export function formatDuration(seconds: number): string {
  const total = Math.round(seconds)
  const minutes = Math.floor(total / 60)
  const secs = total % 60
  return `${minutes}:${secs.toString().padStart(2, '0')}`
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
