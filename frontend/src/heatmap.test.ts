import { describe, expect, it } from 'vitest'
import { groupBySegment, indexOfMax, parseSensorName, temperatureColor } from './heatmap'

describe('parseSensorName', () => {
  it('reads the segment and sensor number', () => {
    expect(parseSensorName('seg3_t2')).toEqual({ name: 'seg3_t2', segment: 3, index: 2 })
    expect(parseSensorName('current_a')).toBeNull()
  })
})

describe('groupBySegment', () => {
  it('groups by segment and sorts numerically', () => {
    const groups = groupBySegment(['seg10_t1', 'seg2_t2', 'seg2_t1', 'time_s'])
    expect(groups.map((g) => g.segment)).toEqual([2, 10])
    expect(groups[0].sensors.map((s) => s.name)).toEqual(['seg2_t1', 'seg2_t2'])
  })
})

describe('temperatureColor', () => {
  it('uses the end colors outside the scale', () => {
    expect(temperatureColor(10)).toBe('rgb(59, 130, 246)')
    expect(temperatureColor(70)).toBe('rgb(220, 38, 38)')
  })

  it('hits each color stop exactly', () => {
    expect(temperatureColor(55)).toBe('rgb(249, 115, 22)')
  })

  it('blends between stops', () => {
    // Halfway between the 55 C orange and the 60 C red
    expect(temperatureColor(57.5)).toBe('rgb(235, 77, 30)')
  })
})

describe('indexOfMax', () => {
  it('finds the hottest sample and skips missing values', () => {
    expect(indexOfMax([30, null, 45, 44])).toBe(2)
    expect(indexOfMax([null, null])).toBe(0)
  })
})
