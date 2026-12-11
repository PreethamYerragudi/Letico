import test from 'node:test'
import assert from 'node:assert/strict'
import { distanceMiles, filterTeams } from './teamFilters.js'

const origin = { latitude: 0, longitude: 0 }
const teams = [
  { team_name: 'Near Football', sport: 'Football', member_count: 5, latitude: 0, longitude: 0.01 },
  { team_name: 'Far Football', sport: 'Football', member_count: 6, latitude: 0, longitude: 1 },
  { team_name: 'Near Tennis', sport: 'Tennis', member_count: 21, latitude: 0, longitude: 0 },
  { team_name: 'Unknown Football', sport: 'Football', member_count: 10, latitude: null, longitude: null },
]

test('distance uses miles and handles zero coordinates and unknown locations', () => {
  assert.equal(distanceMiles(origin, origin), 0)
  assert.ok(Math.abs(distanceMiles(origin, { latitude: 0, longitude: 1 }) - 69.0934) < 0.001)
  assert.equal(distanceMiles(origin, teams[3]), null)
  assert.equal(distanceMiles(null, teams[0]), null)
  assert.ok(Number.isFinite(distanceMiles(origin, { latitude: 0, longitude: 180 })))
})

test('member ranges include their boundaries', () => {
  const sizes = [1, 5, 6, 10, 11, 20, 21, 50].map(member_count => ({ team_name: 'Team', member_count }))
  for (const [members, expected] of [['1-5', [1, 5]], ['6-10', [6, 10]], ['11-20', [11, 20]], ['21+', [21, 50]]]) {
    assert.deepEqual(filterTeams(sizes, { members }).map(team => team.member_count), expected)
  }
})

test('distance excludes unknown and out-of-range teams only when active', () => {
  assert.equal(filterTeams(teams).length, 4)
  assert.equal(filterTeams(teams, { origin }).length, 4)
  assert.deepEqual(filterTeams(teams, { radius: '5', origin }).map(team => team.team_name), ['Near Football', 'Near Tennis'])
  assert.equal(filterTeams(teams, { radius: '5' }).length, 0)
  assert.equal(filterTeams(teams, { radius: '100', origin }).length, 3)
})

test('all filters combine and clearing filters restores all teams', () => {
  const result = filterTeams(teams, { search: ' FOOTBALL ', sport: 'Football', members: '1-5', radius: '5', origin })
  assert.deepEqual(result.map(team => team.team_name), ['Near Football'])
  assert.ok(result[0].distance > 0)
  assert.equal(filterTeams(teams, { sport: 'Tennis', members: '1-5' }).length, 0)
  assert.equal(filterTeams(teams).length, 4)
  assert.equal(Object.hasOwn(teams[0], 'distance'), false)
})
