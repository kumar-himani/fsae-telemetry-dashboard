// Helpers for the segment heatmap: grouping sensors and picking colors.

export type SensorPosition = { name: string; segment: number; index: number }

// "seg3_t2" -> { segment: 3, index: 2 }. Returns null for names that don't match.
export function parseSensorName(name: string): SensorPosition | null {
  const match = /^seg(\d+)_t(\d+)$/.exec(name)
  return match ? { name, segment: Number(match[1]), index: Number(match[2]) } : null
}

// Sensor names grouped into rows by segment, both sorted numerically (seg2 before seg10).
export function groupBySegment(names: string[]): { segment: number; sensors: SensorPosition[] }[] {
  const groups = new Map<number, SensorPosition[]>()
  for (const name of names) {
    const position = parseSensorName(name)
    if (!position) continue
    groups.set(position.segment, [...(groups.get(position.segment) ?? []), position])
  }
  return [...groups.entries()]
    .sort(([a], [b]) => a - b)
    .map(([segment, sensors]) => ({ segment, sensors: sensors.sort((a, b) => a.index - b.index) }))
}

// Color stops from cool to hot. Between stops the color is blended.
const COLOR_STOPS: [number, [number, number, number]][] = [
  [25, [59, 130, 246]],  // blue
  [40, [34, 197, 94]],   // green
  [50, [234, 179, 8]],   // yellow
  [55, [249, 115, 22]],  // orange: warning
  [60, [220, 38, 38]],   // red: limit
]

export function temperatureColor(celsius: number): string {
  const first = COLOR_STOPS[0]
  const last = COLOR_STOPS[COLOR_STOPS.length - 1]
  if (celsius <= first[0]) return rgb(first[1])
  if (celsius >= last[0]) return rgb(last[1])

  for (let i = 1; i < COLOR_STOPS.length; i++) {
    const [high, highColor] = COLOR_STOPS[i]
    if (celsius <= high) {
      const [low, lowColor] = COLOR_STOPS[i - 1]
      const t = (celsius - low) / (high - low)
      return rgb(lowColor.map((c, k) => Math.round(c + (highColor[k] - c) * t)) as [number, number, number])
    }
  }
  return rgb(last[1])
}

function rgb([r, g, b]: [number, number, number]): string {
  return `rgb(${r}, ${g}, ${b})`
}

// Index of the largest value, skipping nulls. Used to start the slider at the hottest moment.
export function indexOfMax(values: (number | null)[]): number {
  let best = 0
  let bestValue = -Infinity
  values.forEach((value, i) => {
    if (value !== null && value > bestValue) {
      bestValue = value
      best = i
    }
  })
  return best
}
