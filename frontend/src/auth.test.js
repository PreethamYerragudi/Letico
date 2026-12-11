import assert from 'node:assert/strict'
import test from 'node:test'
import { requestApi } from './auth.js'

test('API queries retain the trailing path slash and encode filter values', async t => {
  const controller = new AbortController()
  let request
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    request = { url, options }
    return { ok: true, json: async () => ({ teams: [] }) }
  })
  await requestApi('teams/available', { query: { search: 'A & B', sport: 'Football', page: 2 }, signal: controller.signal })
  assert.equal(request.url, '/api/teams/available/?search=A+%26+B&sport=Football&page=2')
  assert.equal(request.options.signal, controller.signal)
  assert.equal(request.options.credentials, 'same-origin')
  assert.equal('query' in request.options, false)
})

test('API calls without filters preserve their URL and surface validation errors', async t => {
  t.mock.method(globalThis, 'fetch', async url => {
    assert.equal(url, '/api/dashboard/')
    return { ok: false, status: 400, json: async () => ({ error: 'Invalid filter' }) }
  })
  await assert.rejects(requestApi('dashboard'), { message: 'Invalid filter', status: 400 })
})
