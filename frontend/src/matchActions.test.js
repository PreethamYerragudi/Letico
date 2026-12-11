import assert from 'node:assert/strict'
import test from 'node:test'
import { matchActions } from './matchActions.js'

const pending = { status: 'pending', can_change: true, schedule: {}, proposal_from_us: false }
test('only leaders can act and terminal or started matches have no controls', () => {
  assert.deepEqual(matchActions(pending, false), [])
  assert.deepEqual(matchActions({ ...pending, can_change: false }, true), [])
})
test('opposing leader can accept and decline but proposer cannot', () => {
  assert.deepEqual(matchActions(pending, true), ['accept', 'decline', 'reschedule', 'cancel'])
  assert.deepEqual(matchActions({ ...pending, proposal_from_us: true }, true), ['reschedule', 'cancel'])
})
test('confirmed reschedule proposal requires opposing approval', () => {
  const accepted = { ...pending, status: 'accepted' }
  assert.deepEqual(matchActions(accepted, true), ['reschedule', 'cancel'])
  assert.deepEqual(matchActions({ ...accepted, proposed_schedule: {} }, true), ['accept', 'decline', 'reschedule', 'cancel'])
  assert.deepEqual(matchActions({ ...accepted, proposed_schedule: {}, proposal_from_us: true }, true), ['withdraw', 'reschedule', 'cancel'])
})
test('legacy invitation must be scheduled before acceptance', () => {
  assert.deepEqual(matchActions({ ...pending, schedule: null }, true), ['decline', 'reschedule', 'cancel'])
})
