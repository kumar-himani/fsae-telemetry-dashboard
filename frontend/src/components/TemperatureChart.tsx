import { useMemo } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatDuration, toChartRows } from '../format'
import type { Temperatures } from '../api/types'

type Props = { temperatures: Temperatures }

export function TemperatureChart({ temperatures }: Props) {
  const rows = useMemo(
    () =>
      toChartRows(temperatures.time_s, {
        max: temperatures.pack_max_c,
        avg: temperatures.pack_avg_c,
        min: temperatures.pack_min_c,
      }),
    [temperatures],
  )

  return (
    <section className="panel">
      <h2>Pack temperature</h2>
      <p className="muted">
        Hottest, average, and coolest cell over the run, after removing bad sensor readings.
      </p>
      <div className="chart">
        <ResponsiveContainer width="100%" height={340}>
          <LineChart data={rows} margin={{ top: 10, right: 20, bottom: 10, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--grid)" />
            <XAxis
              dataKey="time"
              type="number"
              domain={['dataMin', 'dataMax']}
              tickFormatter={formatDuration}
              stroke="var(--muted)"
            />
            <YAxis
              domain={[20, 65]}
              ticks={[20, 30, 40, 50, 60]}
              unit=" °C"
              width={70}
              stroke="var(--muted)"
            />
            <Tooltip
              labelFormatter={(t) => `Time ${formatDuration(Number(t))}`}
              formatter={(value) => `${Number(value).toFixed(1)} °C`}
            />
            <Legend itemSorter={null} />
            <ReferenceLine
              y={temperatures.limit_c}
              stroke="var(--bad)"
              strokeDasharray="6 4"
              label={{ value: '60 °C limit', position: 'insideTopRight', fill: 'var(--bad)' }}
            />
            <ReferenceLine
              y={temperatures.warning_c}
              stroke="var(--warn)"
              strokeDasharray="4 4"
              label={{ value: '55 °C warning', position: 'insideBottomLeft', fill: 'var(--warn)' }}
            />
            <Line type="monotone" dataKey="max" name="Hottest cell" stroke="var(--bad)" dot={false} strokeWidth={2} />
            <Line type="monotone" dataKey="avg" name="Average" stroke="var(--accent)" dot={false} strokeWidth={2} />
            <Line type="monotone" dataKey="min" name="Coolest cell" stroke="var(--good)" dot={false} strokeWidth={2} />
          </LineChart>
        </ResponsiveContainer>
      </div>
    </section>
  )
}
