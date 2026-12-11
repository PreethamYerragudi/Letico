export function distanceMiles(origin, team) {
  if (!origin || team.latitude == null || team.longitude == null) return null
  const rad = degrees => degrees * Math.PI / 180
  const deltaLat = rad(team.latitude - origin.latitude)
  const deltaLon = rad(team.longitude - origin.longitude)
  const a = Math.sin(deltaLat / 2) ** 2 + Math.cos(rad(origin.latitude)) * Math.cos(rad(team.latitude)) * Math.sin(deltaLon / 2) ** 2
  return 3958.7613 * 2 * Math.asin(Math.sqrt(Math.min(1, Math.max(0, a))))
}

export function filterTeams(teams, { search = '', sport = '', members = '', radius = '', origin = null } = {}) {
  const ranges = { '1-5': [1, 5], '6-10': [6, 10], '11-20': [11, 20], '21+': [21, Infinity] }
  return teams.map(team => ({ ...team, distance: distanceMiles(origin, team) })).filter(team => {
    if (!team.team_name.toLowerCase().includes(search.trim().toLowerCase())) return false
    if (sport && team.sport !== sport) return false
    const range = ranges[members]
    if (range && (team.member_count < range[0] || team.member_count > range[1])) return false
    return !radius || (team.distance !== null && team.distance <= Number(radius))
  })
}

export function currentLocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) { reject(new Error('Location is unavailable in this browser.')); return }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({ latitude: coords.latitude, longitude: coords.longitude }),
      error => reject(new Error(error.code === 1
        ? 'Location permission was denied. Allow location access in your browser and try again.'
        : 'Could not find your location. Please try again.')),
      { timeout: 10000, maximumAge: 60000 },
    )
  })
}
