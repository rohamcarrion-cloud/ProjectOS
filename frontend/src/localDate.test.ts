import assert from 'node:assert/strict'
import test from 'node:test'
import { localToday, msUntilNextLocalMidnight } from './localDate.ts'

test('localToday uses the local calendar day', () => {
  const date = new Date(2026, 11, 25, 23, 30, 0)
  assert.equal(localToday(date), '2026-12-25')
})

test('msUntilNextLocalMidnight counts down to the next local day', () => {
  const date = new Date(2026, 11, 25, 23, 59, 0)
  assert.equal(msUntilNextLocalMidnight(date), 60_000)
})
