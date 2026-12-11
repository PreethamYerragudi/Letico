import { useEffect, useRef, useState } from 'react'
import { requestApi, submitApi } from './auth'
import './Dashboard.css'
import LocationFields from './LocationFields'
import { currentLocation, distanceMiles } from './teamFilters'

const icons = { Football: '⚽', Basketball: '🏀', Tennis: '🎾', Cricket: '🏏', Volleyball: '🏐', Running: '👟' }

export default function Dashboard({ user, onLogout, loggingOut, sessionError }) {
  const [teams, setTeams] = useState([])
  const [sports, setSports] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [mode, setMode] = useState('create')
  const [available, setAvailable] = useState([])
  const [dialogOpen, setDialogOpen] = useState(false)
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(false)
  const [searchAttempt, setSearchAttempt] = useState(0)
  const [finding, setFinding] = useState(false)
  const [dialogError, setDialogError] = useState('')
  const [saving, setSaving] = useState(false)
  const [search, setSearch] = useState('')
  const [sportFilter, setSportFilter] = useState('')
  const [memberFilter, setMemberFilter] = useState('')
  const [radius, setRadius] = useState('')
  const [origin, setOrigin] = useState(null)
  const [locating, setLocating] = useState(false)
  const [locationError, setLocationError] = useState('')
  const [formVersion, setFormVersion] = useState(0)
  async function locatePlayer() {
    setLocating(true)
    setLocationError('')
    try { setOrigin(await currentLocation()); setPage(1); setFinding(true) }
    catch (error) { setLocationError(error.message) }
    finally { setLocating(false) }
  }
  function clearFilters() {
    setSearch(''); setSportFilter(''); setMemberFilter(''); setRadius('')
    setPage(1); setFinding(true); setSearchAttempt(value => value + 1)
    setLocationError('')
  }
  const dialog = useRef(null)
  const createForm = useRef(null)

  function handleError(error, setter) {
    if (error.status === 401) { window.location.replace('/'); return }
    setter(error.message)
  }
  async function loadDashboard() {
    setLoading(true)
    setError('')
    try {
      const data = await requestApi('dashboard')
      setTeams(data.teams)
      setSports(data.sports)
    } catch (error) { handleError(error, setError) }
    finally { setLoading(false) }
  }
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    requestApi('dashboard', { signal: controller.signal }).then(data => {
      if (active) { setTeams(data.teams); setSports(data.sports) }
    }).catch(error => { if (active) handleError(error, setError) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false; controller.abort() }
  }, [])

  useEffect(() => {
    if (!dialogOpen || mode !== 'join') return
    let active = true
    const controller = new AbortController()
    const timeout = setTimeout(async () => {
      setFinding(true)
      setDialogError('')
      try {
        const query = { search, sport: sportFilter, members: memberFilter, page }
        if (radius && origin) Object.assign(query, { radius, latitude: origin.latitude, longitude: origin.longitude })
        const result = await requestApi('teams/available', { query, signal: controller.signal })
        if (active) { setAvailable(result.teams); setHasMore(result.has_more) }
      } catch (error) { if (active) { setAvailable([]); setHasMore(false); handleError(error, setDialogError) } }
      finally { if (active) setFinding(false) }
    }, 250)
    return () => { active = false; clearTimeout(timeout); controller.abort() }
  }, [dialogOpen, mode, search, sportFilter, memberFilter, radius, origin, page, searchAttempt])
  function changeFilter(setter, value) {
    setter(value)
    setPage(1)
    setFinding(true)
  }
  function openDialog(nextMode) {
    setMode(nextMode)
    setDialogOpen(true)
    setPage(1)
    setDialogError('')
    setSearch('')
    setSportFilter('')
    setMemberFilter('')
    setRadius('')
    setLocationError('')
    setFormVersion(value => value + 1)
    createForm.current?.reset()
    dialog.current.showModal()
    if (nextMode === 'join') { setAvailable([]); setFinding(true) }
  }
  function addTeam(team) {
    setTeams(current => [...current.filter(item => item.team_id !== team.team_id), team]
      .sort((a, b) => a.team_name.localeCompare(b.team_name)))
    dialog.current.close()
  }
  async function createTeam(event) {
    event.preventDefault()
    if (saving) return
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setSaving(true)
    setDialogError('')
    try {
      const { team } = await submitApi('teams/create', values)
      addTeam(team)
      setNotice(`${team.team_name} is ready. You’re the team leader!`)
    } catch (error) { handleError(error, setDialogError) }
    finally { setSaving(false) }
  }
  async function joinTeam(teamId) {
    if (saving) return
    setSaving(true)
    setDialogError('')
    try {
      const { team } = await submitApi(`teams/${teamId}/join`)
      addTeam(team)
      setNotice(`You’ve joined ${team.team_name}. Welcome to the team!`)
    } catch (error) { handleError(error, setDialogError) }
    finally { setSaving(false) }
  }
  const filtered = available.map(team => ({ ...team, distance: distanceMiles(origin, team) }))
  return <div className="dashboard-page">
    <a className="skip-link" href="#dashboard-main">Skip to content</a>
    <header className="header"><div className="container nav">
      <a className="brand" href="/" aria-label="Letico home"><span className="brand-mark" aria-hidden="true">l<span>↗</span></span>letico<span className="brand-period">.</span></a>
      <nav aria-label="Main navigation"><a href="/dashboard" aria-current="page">My dashboard</a><a href="/">Home</a></nav>
      <div className="nav-actions"><span className="signed-in-user" title={user.username}><span className="user-avatar" aria-hidden="true">{user.username[0].toUpperCase()}</span><span>{user.username}</span></span><button className="button text-button" onClick={onLogout} disabled={loggingOut}>Log out</button></div>
    </div></header>
    <main className="container dashboard-main" id="dashboard-main">
      <div className="dashboard-welcome"><div><div className="eyebrow">YOUR PEOPLE. YOUR NEXT GAME.</div><h1>Hey, {user.username}<span className="welcome-dot">.</span></h1><p>A little friendly competition. A lot of good company.</p></div><span className="dashboard-flower" aria-hidden="true">✳</span></div>
      {sessionError && <p className="form-error" role="alert">{sessionError}</p>}
      {notice && <p className="dashboard-notice" role="status">✓ {notice}</p>}
      <section aria-labelledby="teams-title" className="my-teams">
        <div className="teams-heading"><div><div className="eyebrow">YOUR CLUBHOUSE</div><h2 id="teams-title">My teams {!loading && !error && <span className="team-total">{teams.length}</span>}</h2></div><div className="team-actions"><button className="button outline" onClick={() => openDialog('join')} disabled={loading || !!error}>Join a team <span aria-hidden="true">↗</span></button><button className="button dark" onClick={() => openDialog('create')} disabled={loading || !!error}>Create a team <span aria-hidden="true">＋</span></button></div></div>
        {loading ? <p className="dashboard-loading" role="status">Getting your teams ready…</p> : error ? <div className="dashboard-empty"><p role="alert">{error}</p><button className="button outline" onClick={loadDashboard}>Try again</button></div> : teams.length === 0 ? <div className="dashboard-empty"><span className="empty-icon" aria-hidden="true">⚽</span><h3>Your team story starts here.</h3><p>You haven’t joined a team yet. Find a crew that shares your love of the game, or start one of your own.</p><button className="button dark" onClick={() => openDialog('join')}>Find your first team <span aria-hidden="true">↗</span></button></div> : <div className="dashboard-team-grid">{teams.map(team => <article className="dashboard-team-card" key={team.team_id}><div className="team-card-top"><span className="team-sport-icon" aria-hidden="true">{icons[team.sport] || '🏅'}</span><span className={`role-badge ${team.is_leader ? 'leader' : ''}`}>{team.is_leader ? 'Team leader' : 'Member'}</span></div><span className="eyebrow">{team.sport}</span><h3>{team.team_name}</h3><div className="team-card-bottom"><span>{team.member_count} {team.member_count === 1 ? 'player' : 'players'}</span><span>Led by {team.leader}</span></div><a className="team-page-link" href={`/teams/${team.team_id}`}>View team & calendar <span aria-hidden="true">↗</span></a></article>)}</div>}
      </section>
      <aside className="dashboard-tip"><span aria-hidden="true">↗</span><div><h3>More sports. More possibilities.</h3><p>You can be part of more than one team. There’s always room for a new game.</p></div></aside>
    </main>
    <footer className="container footer"><span>Find your people. Play your game.</span><small>© {new Date().getFullYear()} Letico</small></footer>
    <dialog onClose={() => setDialogOpen(false)} ref={dialog} className="auth-dialog team-dialog" aria-labelledby="team-dialog-title" onCancel={event => { if (saving) event.preventDefault() }} onClick={event => { if (!saving && event.target === dialog.current) dialog.current.close() }}>
      <button className="close-button" aria-label="Close" disabled={saving} onClick={() => dialog.current.close()}>×</button>
      <div className="eyebrow">LET’S PLAY TOGETHER</div><h2 id="team-dialog-title">{mode === 'create' ? 'Build your own crew.' : 'Find your next team.'}</h2>
      {mode === 'create' ? <><p className="auth-intro">Choose a name and a sport. You’ll join as the team leader.</p><form ref={createForm} onSubmit={createTeam}><fieldset disabled={saving}><label>Team name<input name="team_name" required maxLength={150} placeholder="e.g. The Sunday Club" /></label><label>Sport<select name="sport" required defaultValue=""><option value="" disabled>Choose your sport</option>{sports.map(sport => <option key={sport.sport_id} value={sport.sport_id}>{sport.sport_name}</option>)}</select></label><LocationFields key={formVersion} /><p className="password-hint">Your team will be visible to other players, who can join directly.</p><button className="button dark auth-submit" disabled={!sports.length} type="submit">{saving ? 'Creating…' : 'Create team'} <span aria-hidden="true">＋</span></button></fieldset></form></> : <><p className="auth-intro">Meet your next teammates. Join any of these open teams.</p><div className="team-search"><label>Search teams<input type="search" value={search} onChange={event => changeFilter(setSearch, event.target.value)} placeholder="Search by team name" /></label><label>Sport<select value={sportFilter} onChange={event => changeFilter(setSportFilter, event.target.value)}><option value="">All sports</option>{sports.map(sport => <option key={sport.sport_id}>{sport.sport_name}</option>)}</select></label><label>Number of members<select value={memberFilter} onChange={event => changeFilter(setMemberFilter, event.target.value)}><option value="">Any team size</option><option value="1-5">1–5 members</option><option value="6-10">6–10 members</option><option value="11-20">11–20 members</option><option value="21+">21+ members</option></select></label><label>Distance<select value={radius} disabled={!origin} onChange={event => changeFilter(setRadius, event.target.value)}><option value="">Any distance</option>{[5, 10, 25, 50, 100].map(miles => <option key={miles} value={miles}>Within {miles} miles</option>)}</select></label></div><div className="location-actions"><button className="button outline" disabled={locating} onClick={locatePlayer}>{locating ? 'Finding location…' : origin ? 'Update my location' : 'Use my location'}</button><button className="auth-switch" onClick={clearFilters}>Clear filters</button></div><p className="password-hint">{origin ? 'Selecting a distance limit sends your coordinates to the server for this search. Distances are straight-line estimates. Teams without a location are excluded when a distance limit is selected.' : 'Use your location to enable distance filtering. Your coordinates are sent to the server only when a distance limit is selected.'}</p>{locationError && <p className="form-error" role="alert">{locationError}</p>}<p className="filter-count" role="status">{!finding && `Page ${page} · ${filtered.length} ${filtered.length === 1 ? 'team' : 'teams'}${hasMore ? ' · more available' : ''}`}</p>{finding ? <p role="status">Finding teams…</p> : <div className="available-teams">{filtered.map(team => <article className="available-team" key={team.team_id}><span className="available-icon" aria-hidden="true">{icons[team.sport] || '🏅'}</span><div><h3>{team.team_name}</h3><p>{team.sport} · {team.member_count} {team.member_count === 1 ? 'player' : 'players'}</p><p>Led by {team.leader}</p><p>{team.location_name || 'Venue not named'} · {team.latitude == null ? 'Location not set' : team.distance == null ? 'Enable location for distance' : `${team.distance < 0.1 ? 'Less than 0.1' : team.distance.toFixed(1)} mi away`}</p></div><button className="button outline" disabled={saving} onClick={() => joinTeam(team.team_id)} aria-label={`Join ${team.team_name}`}>{saving ? 'Joining…' : 'Join'}</button></article>)}{!filtered.length && !dialogError && <p className="no-teams">No teams match this search. Try clearing filters or returning to the previous page.<button className="auth-switch" onClick={() => { setMode('create'); setDialogError('') }}>Create a team instead</button></p>}</div>}{!finding && <div className="location-actions"><button className="button outline" disabled={page === 1} onClick={() => { setPage(value => value - 1); setFinding(true) }}>Previous</button><button className="button outline" disabled={!hasMore} onClick={() => { setPage(value => value + 1); setFinding(true) }}>Next</button></div>}</>}
      {dialogError && <div className="form-error" role="alert">{dialogError}{mode === 'join' && !saving && <button className="auth-switch" onClick={() => { setFinding(true); setSearchAttempt(value => value + 1) }}>Refresh teams</button>}</div>}
    </dialog>
  </div>
}
