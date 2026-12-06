import { describe, expect, it } from 'vitest'
import { formatDuration, formatTemp, toChartRows } from './format'

describe('formatDuration', () => {
  it('shows minutes and zero-padded seconds', () => {
    expect(formatDuration(0)).toBe('0:00')
    expect(formatDuration(65)).toBe('1:05')
    expect(formatDuration(1500)).toBe('25:00')
  })
})

describe('formatTemp', () => {
  it('rounds to one decimal and handles missing values', () => {
    expect(formatTemp(57.24)).toBe('57.2 °C')
    expect(formatTemp(null)).toBe('–')
  })
})

describe('toChartRows', () => {
  it('turns parallel arrays into one row per sample', () => {
    expect(toChartRows([0, 5], { max: [30, null], avg: [28, 29] })).toEqual([
      { time: 0, max: 30, avg: 28 },
      { time: 5, max: null, avg: 29 },
    ])
  })
})
