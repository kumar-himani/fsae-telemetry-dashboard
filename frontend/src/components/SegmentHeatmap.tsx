import { useEffect, useMemo, useState } from 'react'
import { formatDuration, formatTemp } from '../format'
import { nearestIndex } from '../alerts'
import { groupBySegment, indexOfMax, temperatureColor } from '../heatmap'
import type { SensorHealth, Temperatures } from '../api/types'

// A request to show a specific time. `id` changes on every request, so asking for the
// same time twice still moves the slider back there.
export type HeatmapFocus = { time_s: number; id: number }

type Props = {
  temperatures: Temperatures
  sensorHealth: SensorHealth[]
  focus?: HeatmapFocus | null
}

const PLAY_STEP_MS = 80

export function SegmentHeatmap({ temperatures, sensorHealth, focus }: Props) {
  const segments = useMemo(() => groupBySegment(Object.keys(temperatures.sensors)), [temperatures])
  const statusByName = useMemo(
    () => new Map(sensorHealth.map((s) => [s.name, s])),
    [sensorHealth],
  )
  const peakIndex = useMemo(() => indexOfMax(temperatures.pack_max_c), [temperatures])
  const lastIndex = temperatures.time_s.length - 1

  // Start at the hottest moment of the run, since that's what the team cares about most
  const [index, setIndex] = useState(peakIndex)
  const [playing, setPlaying] = useState(false)

  // Jump to a time when another panel (like Alerts) asks for it. This runs during render
  // instead of in an effect, which is React's recommended way to respond to a prop change.
  const [appliedFocusId, setAppliedFocusId] = useState<number | null>(null)
  if (focus && focus.id !== appliedFocusId) {
    setAppliedFocusId(focus.id)
    setPlaying(false)
    setIndex(nearestIndex(temperatures.time_s, focus.time_s))
  }

  // While playing, move forward one sample at a time until the end of the run
  const atEnd = index >= lastIndex
  useEffect(() => {
    if (!playing || atEnd) return
    const timer = setTimeout(() => setIndex((i) => i + 1), PLAY_STEP_MS)
    return () => clearTimeout(timer)
  }, [playing, atEnd, index])

  const isPlaying = playing && !atEnd

  const togglePlay = () => {
    if (!isPlaying && atEnd) setIndex(0) // replay from the start
    setPlaying(!isPlaying)
  }

  const time = temperatures.time_s[index]

  return (
    <section className="panel" id="heatmap">
      <h2>Segment heatmap</h2>
      <p className="muted">
        Every sensor at one moment in the run. Drag the slider or press play to watch the pack heat up.
      </p>

      <div className="heatmap-controls">
        <button type="button" onClick={togglePlay}>
          {isPlaying ? 'Pause' : 'Play'}
        </button>
        <button type="button" onClick={() => { setPlaying(false); setIndex(peakIndex) }}>
          Jump to peak
        </button>
        <input
          type="range"
          min={0}
          max={lastIndex}
          value={index}
          onChange={(e) => { setPlaying(false); setIndex(Number(e.target.value)) }}
          aria-label="Time in run"
        />
        <span className="heatmap-time">{formatDuration(time)}</span>
      </div>

      <p className="muted heatmap-swipe-hint">Swipe sideways to see every sensor.</p>
      {/* Scrolls sideways on narrow screens so the cells keep a readable size */}
      <div className="heatmap-scroll" tabIndex={0} aria-label="Heatmap, scrolls sideways on small screens">
      <div className="heatmap" role="table" aria-label={`Sensor temperatures at ${formatDuration(time)}`}>
        {segments.map(({ segment, sensors }) => {
          const values = sensors.map((s) => temperatures.sensors[s.name][index])
          const known = values.filter((v): v is number => v !== null)
          const hottest = known.length ? Math.max(...known) : null

          return (
            <div className="heatmap-row" role="row" key={segment}>
              <div className="heatmap-label" role="rowheader">Segment {segment}</div>
              {sensors.map((sensor, i) => {
                const value = values[i]
                const health = statusByName.get(sensor.name)
                const flagged = health && health.status !== 'ok'
                const title = [
                  sensor.name,
                  value === null ? 'reading removed' : formatTemp(value),
                  flagged ? `sensor ${health.status}` : null,
                ].filter(Boolean).join(' · ')

                return (
                  <div
                    key={sensor.name}
                    role="cell"
                    title={title}
                    aria-label={title}
                    className={`heatmap-cell ${value === null ? 'missing' : ''}`}
                    style={value === null ? undefined : { background: temperatureColor(value) }}
                  >
                    <span className="heatmap-value">{value === null ? '–' : value.toFixed(1)}</span>
                    <span className="heatmap-sensor">
                      t{sensor.index}
                      {flagged && <span className="heatmap-flag" aria-hidden="true"> ⚠</span>}
                    </span>
                  </div>
                )
              })}
              <div className="heatmap-max" role="cell">max {formatTemp(hottest)}</div>
            </div>
          )
        })}
      </div>
      </div>

      <div className="heatmap-legend" aria-hidden="true">
        <span>25 °C</span>
        <div className="heatmap-scale" />
        <span>60 °C</span>
        <span className="muted">· ⚠ noisy or faulty sensor · – reading removed</span>
      </div>
    </section>
  )
}
