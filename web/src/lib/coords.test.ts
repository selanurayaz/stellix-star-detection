import { describe, expect, it } from 'vitest'
import { toCsv } from './csv'
import { dataToPng, pngToData } from './coords'

const frame = { ox: 100, oy: 1700, stride: 2, width: 500, height: 500 }

describe('coords', () => {
  it('round-trips data coordinates through the preview grid', () => {
    const { u, v } = dataToPng(frame, 350.5, 1900.25)
    const back = pngToData(frame, u, v)
    expect(back.x).toBeCloseTo(350.5)
    expect(back.y).toBeCloseTo(1900.25)
  })

  it('puts the lowest data row at the bottom of the flipped preview', () => {
    expect(dataToPng(frame, 100, 1700).v).toBeCloseTo(499.5)
    expect(dataToPng(frame, 100, 1700 + 998).v).toBeCloseTo(0.5)
  })
})

describe('csv', () => {
  it('quotes special characters and leaves null empty', () => {
    expect(toCsv([{ a: 'x,y', b: null, c: 3 }])).toBe('a,b,c\n"x,y",,3')
  })
})
