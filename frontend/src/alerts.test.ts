import { describe, expect, it } from 'vitest'
import { countByFilter, matchesFilter, nearestIndex } from './alerts'
import type { Alert } from './api/types'

const alert = (level: Alert['level']): Alert => ({
  level,
  sensor: 'seg3_t2',
  segment: 3,
  start_s: 100,
  end_s: 200,
  peak_c: level === 'sensor' ? null : 56,
  message: '',
})

describe('alert filters', () => {
  const alerts = [alert('critical'), alert('warning'), alert('warning'), alert('sensor')]

  it('counts alerts for each filter', () => {
    expect(countByFilter(alerts)).toEqual({ all: 4, temperature: 3, sensor: 1 })
  })

  it('separates temperature alerts from sensor alerts', () => {
    expect(matchesFilter(alert('critical'), 'temperature')).toBe(true)
    expect(matchesFilter(alert('sensor'), 'temperature')).toBe(false)
    expect(matchesFilter(alert('sensor'), 'sensor')).toBe(true)
  })
})

describe('nearestIndex', () => {
  it('finds the closest sample time', () => {
    expect(nearestIndex([0, 5, 10, 15], 11)).toBe(2)
    expect(nearestIndex([0, 5, 10, 15], 99)).toBe(3)
    expect(nearestIndex([0, 5, 10, 15], -3)).toBe(0)
  })
})
