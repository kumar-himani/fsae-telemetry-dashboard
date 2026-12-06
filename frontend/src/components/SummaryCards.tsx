import { formatDuration, formatTemp } from '../format'
import type { Summary } from '../api/types'

type Props = { summary: Summary }

type Card = {
  label: string
  value: string
  detail: string
  tone?: 'good' | 'warn' | 'bad'
}

export function SummaryCards({ summary }: Props) {
  const marginTone = summary.margin_to_limit_c <= 0 ? 'bad' : summary.margin_to_limit_c < 5 ? 'warn' : 'good'
  const sensorTone = summary.faulty_sensors > 0 ? 'bad' : summary.noisy_sensors > 0 ? 'warn' : 'good'

  const cards: Card[] = [
    {
      label: 'Peak cell temperature',
      value: formatTemp(summary.peak_temp_c),
      detail: `${summary.peak_sensor} at ${formatDuration(summary.peak_time_s)}`,
    },
    {
      label: 'Margin to 60 °C limit',
      value: `${summary.margin_to_limit_c.toFixed(1)} °C`,
      detail: `${formatDuration(summary.time_above_warning_s)} above 55 °C`,
      tone: marginTone,
    },
    {
      label: 'State of charge',
      value: `${summary.soc_start_pct.toFixed(0)}% → ${summary.soc_end_pct.toFixed(0)}%`,
      detail: `Run length ${formatDuration(summary.duration_s)}`,
    },
    {
      label: 'Sensor health',
      value: `${summary.healthy_sensors} ok`,
      detail: `${summary.noisy_sensors} noisy, ${summary.faulty_sensors} faulty`,
      tone: sensorTone,
    },
  ]

  return (
    <section className="cards" aria-label="Run summary">
      {cards.map((card) => (
        <div key={card.label} className={`card ${card.tone ?? ''}`}>
          <div className="card-label">{card.label}</div>
          <div className="card-value">{card.value}</div>
          <div className="card-detail">{card.detail}</div>
        </div>
      ))}
    </section>
  )
}
