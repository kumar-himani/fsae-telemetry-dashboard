import { describe, expect, it } from 'vitest'
import { describeRun, formatDuration, formatFileSize, formatTemp, toChartRows } from './format'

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

describe('formatFileSize', () => {
  it('picks bytes, KB, or MB', () => {
    expect(formatFileSize(812)).toBe('812 B')
    expect(formatFileSize(153600)).toBe('150 KB')
    expect(formatFileSize(5 * 1024 * 1024)).toBe('5.0 MB')
  })
})

describe('describeRun', () => {
  it('summarizes samples, length, and sensors', () => {
    const run = {
      sample_count: 1501,
      duration_s: 1500,
      segments: [{ sensors: ['seg1_t1', 'seg1_t2'] }, { sensors: ['seg2_t1', 'seg2_t2'] }],
    }
    expect(describeRun(run)).toBe('1,501 samples · 25:00 long · 4 sensors in 2 segments')
  })

  it('uses singular words for one sensor', () => {
    expect(describeRun({ sample_count: 10, duration_s: 9, segments: [{ sensors: ['seg1_t1'] }] })).toBe(
      '10 samples · 0:09 long · 1 sensor in 1 segment',
    )
  })
})
