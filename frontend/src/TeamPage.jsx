import { useEffect, useRef, useState } from 'react'
import { requestApi, submitApi } from './auth'
import './Dashboard.css'
import './TeamPage.css'
import LocationFields from './LocationFields'
import { MatchCard, ScheduleFields, ScheduleSummary, TimezoneOptions } from './MatchSchedule'
import { actionLabels } from './matchActions'

const dateKey = (year, month, day) => `${year}-${String(month + 1).padStart(2, '0')}-${String(day).padStart(2, '0')}`

export default function TeamPage({ teamId, user, onLogout, loggingOut, sessionError }) {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  const [formError, setFormError] = useState('')
  const [notice, setNotice] = useState('')
  const [saving, setSaving] = useState(false)
  const [month, setMonth] = useState(() => new Date(new Date().getFullYear(), new Date().getMonth(), 1))
  const [matchAction, setMatchAction] = useState(null)
  const [actionError, setActionError] = useState('')
  const actionDialog = useRef(null)
  const [attempt, setAttempt] = useState(0)
  const [managementMode, setManagementMode] = useState('rename')
  const [managementError, setManagementError] = useState('')
  const [teamName, setTeamName] = useState('')
  const managementDialog = useRef(null)
  const [locationVersion, setLocationVersion] = useState(0)

  function openManagement(mode) {
    setManagementMode(mode)
    setLocationVersion(value => value + 1)
    setManagementError('')
    setTeamName(mode === 'rename' ? data.team.team_name : '')
    managementDialog.current.showModal()
  }
  async function manageTeam(event) {
    event.preventDefault()
    if (saving) return
    setSaving(true)
    setManagementError('')
    const values = managementMode === 'location' ? Object.fromEntries(new FormData(event.currentTarget)) : { team_name: teamName }
    try {
      const result = await submitApi(`teams/${teamId}/${managementMode}`, values)
      if (managementMode === 'delete') {
        window.location.replace('/dashboard')
        return
      }
      setData(current => ({ ...current, team: result.team }))
      setNotice(managementMode === 'location' ? 'Team playing location updated.' : `Team renamed to ${result.team.team_name}.`)
      managementDialog.current.close()
    } catch (error) {
      if (error.status === 401) window.location.replace('/')
      else setManagementError(error.message)
    } finally { setSaving(false) }
  }
  const selectedMonth = dateKey(month.getFullYear(), month.getMonth(), 1).slice(0, 7)
  useEffect(() => {
    let active = true
    const controller = new AbortController()
    requestApi(`teams/${teamId}`, { query: { month: selectedMonth }, signal: controller.signal }).then(result => { if (active) { setData(result); setError('') } })
      .catch(error => {
        if (!active) return
        if (error.status === 401) window.location.replace('/')
        else setError(error.message)
      })
    return () => { active = false; controller.abort() }
  }, [teamId, attempt, selectedMonth])

  async function challenge(event) {
    event.preventDefault()
    if (saving) return
    const form = event.currentTarget
    const values = Object.fromEntries(new FormData(form))
    setSaving(true)
    setFormError('')
    setNotice('')
    try {
      const result = await submitApi(`teams/${teamId}/challenges`, values)
      setData(current => ({ ...current, challenges: [...current.challenges, result.challenge] }))
      const [year, month] = values.match_date.split('-').map(Number)
      setMonth(new Date(year, month - 1, 1))
      setNotice(`Challenge sent to ${result.challenge.opponent} for ${values.match_date}. Awaiting their response.`)
      form.reset()
      setAttempt(value => value + 1)
    } catch (error) {
      if (error.status === 401) window.location.replace('/')
      else setFormError(error.message)
    } finally { setSaving(false) }
  }
  function openMatchAction(item, action) {
    setMatchAction({ item, action })
    setActionError('')
    actionDialog.current.showModal()
  }
  async function updateMatch(event) {
    event.preventDefault()
    if (saving || !matchAction) return
    const { item, action } = matchAction
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setSaving(true)
    setActionError('')
    try {
      const result = await submitApi(`teams/${teamId}/challenges/${item.challenge_id}/actions`, {
        ...values, action, revision: String(item.revision),
      })
      actionDialog.current.close()
      setNotice(action === 'reschedule' ? 'New schedule proposed. The other team must accept it.' : `${actionLabels[action]}: saved.`)
      if (action === 'accept' && result.challenge.match_date) {
        const [year, month] = result.challenge.match_date.split('-').map(Number)
        setMonth(new Date(year, month - 1, 1))
      }
      setAttempt(value => value + 1)
    } catch (error) {
      if (error.status === 401) window.location.replace('/')
      else if (error.status === 409) {
        actionDialog.current.close()
        setNotice(error.message)
        setAttempt(value => value + 1)
      } else setActionError(error.message)
    } finally { setSaving(false) }
  }
  const year = month.getFullYear()
  const monthIndex = month.getMonth()
  const days = new Date(year, monthIndex + 1, 0).getDate()
  const offset = new Date(year, monthIndex, 1).getDay()
  const datedChallenges = data?.month === selectedMonth ? data.challenges : []
  const monthChallenges = datedChallenges.filter(item => item.match_date.startsWith(dateKey(year, monthIndex, 1).slice(0, 7))).sort((a, b) => a.match_date.localeCompare(b.match_date))
  const otherRequests = (data?.open_requests || []).filter(item => !datedChallenges.some(event => event.challenge_id === item.challenge_id))
  return <div className="dashboard-page">
    <TimezoneOptions />
    <header className="header"><div className="container nav"><a className="brand" href="/">letico.</a><nav aria-label="Main navigation"><a href="/dashboard">My dashboard</a><a href="/">Home</a></nav><div className="nav-actions"><span className="signed-in-user" title={user.username}><span>{user.username}</span></span><button className="button text-button" disabled={loggingOut} onClick={onLogout}>Log out</button></div></div></header>
    <main className="container dashboard-main">
      <a className="plain-link" href="/dashboard">← Back to my teams</a>
      {sessionError && <p className="form-error" role="alert">{sessionError}</p>}
      {error ? <div className="dashboard-empty"><p role="alert">{error}</p><button className="button outline" onClick={() => { setError(''); setAttempt(value => value + 1) }}>Try again</button></div> : !data ? <p className="dashboard-loading" role="status">Loading your team…</p> : <>
        <div className="dashboard-welcome team-welcome"><div><div className="eyebrow">{data.team.sport} · YOUR TEAM</div><h1>{data.team.team_name}</h1><p>{data.team.member_count} {data.team.member_count === 1 ? 'player' : 'players'} · Led by {data.team.leader}</p></div><span className="role-badge leader">{data.team.is_leader ? 'Team leader' : 'Member'}</span></div>
        {data.team.is_leader && <div className="team-management-actions"><button className="button outline" disabled={saving} onClick={() => openManagement('rename')}>Rename team</button><button className="button outline" disabled={saving} onClick={() => openManagement('location')}>Edit location</button><button className="button danger-outline" disabled={saving} onClick={() => openManagement('delete')}>Delete team</button></div>}
        {notice && <p className="dashboard-notice" role="status">{notice}</p>}
        <div className="team-schedule-layout">
          <section className="challenge-panel" aria-labelledby="challenge-title"><div className="eyebrow">A LITTLE FRIENDLY COMPETITION</div><h2 id="challenge-title">{data.team.is_leader ? 'Challenge a team' : 'Team challenges'}</h2>
            {data.team.is_leader ? <><p>Pick another {data.team.sport.toLowerCase()} team and propose a time and place to play.</p>{data.opponents.length ? <form onSubmit={challenge}><fieldset disabled={saving}><label>Opponent<select name="opponent" required defaultValue=""><option value="" disabled>Choose a team</option>{data.opponents.map(team => <option value={team.team_id} key={team.team_id}>{team.team_name}</option>)}</select></label><ScheduleFields venue={data.team.location_name} /><button className="button dark" type="submit">{saving ? 'Sending…' : 'Send challenge'} <span aria-hidden="true">↗</span></button></fieldset>{formError && <p className="form-error" role="alert">{formError}</p>}</form> : <p className="no-teams">No other {data.team.sport.toLowerCase()} teams yet. Check back when another team joins.</p>}<p className="schedule-note">The other team must accept before a match is confirmed. Conflicting confirmed matches cannot be booked.</p></> : <p>Your team leader can send challenges. Follow your team’s proposed games on the calendar.</p>}
          </section>
          <section className="calendar-panel" aria-labelledby="calendar-title"><div className="calendar-heading"><div><div className="eyebrow">GAME DAYS</div><h2 id="calendar-title">Team calendar</h2></div><button className="button outline" onClick={() => setMonth(new Date(new Date().getFullYear(), new Date().getMonth(), 1))}>Today</button></div><div className="month-controls"><button className="button outline" aria-label="Previous month" onClick={() => setMonth(new Date(year, monthIndex - 1, 1))}>←</button><h3 aria-live="polite">{month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</h3><button className="button outline" aria-label="Next month" onClick={() => setMonth(new Date(year, monthIndex + 1, 1))}>→</button></div>
            {data.month !== selectedMonth && <p role="status">Loading this month…</p>}<div className="calendar-scroll"><table className="team-calendar"><caption className="sr-only">Team challenges for {month.toLocaleDateString(undefined, { month: 'long', year: 'numeric' })}</caption><thead><tr>{['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map(day => <th scope="col" key={day}>{day}</th>)}</tr></thead><tbody>{Array.from({ length: Math.ceil((offset + days) / 7) }, (_, row) => <tr key={row}>{Array.from({ length: 7 }, (_, col) => {
              const day = row * 7 + col - offset + 1
              if (day < 1 || day > days) return <td className="outside-month" key={col} />
              const key = dateKey(year, monthIndex, day)
              const events = datedChallenges.filter(item => item.match_date === key)
              return <td key={col} className={key === data.today ? 'calendar-today' : ''}><time dateTime={key}>{day}</time>{events.map(item => <div className={`calendar-event ${item.status}`} key={item.challenge_id}><strong>vs {item.opponent}</strong><span>{item.schedule?.match_time} {item.schedule?.match_timezone}</span><span>{item.direction} · {item.status}</span></div>)}</td>
            })}</tr>)}</tbody></table></div>
            <div className="calendar-agenda"><h3>This month</h3>{monthChallenges.length ? monthChallenges.map(item => <MatchCard key={item.challenge_id} item={item} isLeader={data.team.is_leader} saving={saving} onAction={openMatchAction} />) : <p>No challenges this month yet.</p>}</div>
            {otherRequests.length > 0 && <div className="calendar-agenda"><h3>Other open requests</h3><p>Proposals outside this month and older challenges needing a schedule.</p>{otherRequests.map(item => <MatchCard key={item.challenge_id} item={item} isLeader={data.team.is_leader} saving={saving} onAction={openMatchAction} />)}</div>}
          </section>
        </div>
      </>}
    </main>
    <dialog ref={actionDialog} className="auth-dialog" aria-labelledby="match-action-title" onCancel={event => { if (saving) event.preventDefault() }}>
      <button className="close-button" aria-label="Close" disabled={saving} onClick={() => actionDialog.current.close()}>×</button>
      {matchAction && <>
        <h2 id="match-action-title">{actionLabels[matchAction.action]}</h2>
        <p className="auth-intro">Match against {matchAction.item.opponent}</p>
        <form key={`${matchAction.item.challenge_id}-${matchAction.item.revision}-${matchAction.action}`} onSubmit={updateMatch}><fieldset disabled={saving}>
          {matchAction.action === 'reschedule' ? <><ScheduleFields initial={matchAction.item.proposed_schedule || matchAction.item.schedule} venue={data?.team.location_name} /><p>The other team must approve this proposal. Any confirmed booking stays in place until then.</p></> : <>
            <ScheduleSummary schedule={matchAction.item.proposed_schedule || matchAction.item.schedule} />
            <p>{matchAction.action === 'cancel' ? 'Cancel the entire match and any proposed schedule change? This releases the confirmed booking for both teams.' : matchAction.action === 'decline' && matchAction.item.status === 'accepted' ? 'Decline this change and keep the original confirmed booking?' : matchAction.action === 'withdraw' ? 'Withdraw this proposed change? The original schedule will remain.' : matchAction.action === 'accept' ? 'Confirm this time and venue for both teams?' : 'Decline this challenge?'}</p>
          </>}
          <div className="management-dialog-actions"><button className="button outline" type="button" onClick={() => actionDialog.current.close()}>Back</button><button className={`button ${matchAction.action === 'cancel' ? 'danger' : 'dark'}`} type="submit">{saving ? 'Saving…' : actionLabels[matchAction.action]}</button></div>
        </fieldset>{actionError && <p className="form-error" role="alert">{actionError}</p>}</form>
      </>}
    </dialog>
    <dialog ref={managementDialog} className="auth-dialog" aria-labelledby="manage-team-title" onCancel={event => { if (saving) event.preventDefault() }} onClick={event => { if (!saving && event.target === managementDialog.current) managementDialog.current.close() }}>
      <button className="close-button" aria-label="Close" disabled={saving} onClick={() => managementDialog.current.close()}>×</button>
      <div className="eyebrow">TEAM SETTINGS</div>
      <h2 id="manage-team-title">{managementMode === 'location' ? 'Team playing location' : managementMode === 'rename' ? 'Rename your team' : 'Delete this team?'}</h2>
      <p className="auth-intro">{managementMode === 'location' ? 'Set the public venue your team plays at for nearby team searches.' : managementMode === 'rename' ? 'Give your crew a new name. Your members and challenges stay with you.' : 'This permanently deletes the team, all memberships, and its challenges from both teams’ calendars. Player accounts and other teams are kept. This cannot be undone.'}</p>
      <form onSubmit={manageTeam}><fieldset disabled={saving}>
        {managementMode === 'location' ? <LocationFields key={locationVersion} initial={data?.team} /> : <label>{managementMode === 'rename' ? 'Team name' : <>Type <strong>{data?.team.team_name}</strong> to confirm</>}<input name="team_name" required maxLength={150} value={teamName} onChange={event => setTeamName(event.target.value)} autoComplete="off" /></label>}
        <div className="management-dialog-actions"><button className="button outline" type="button" onClick={() => managementDialog.current.close()}>Cancel</button><button className={`button ${managementMode === 'delete' ? 'danger' : 'dark'}`} type="submit" disabled={managementMode === 'delete' ? teamName !== data?.team.team_name : managementMode === 'rename' && !teamName.trim()}>{saving ? 'Please wait…' : managementMode === 'delete' ? 'Delete team' : managementMode === 'location' ? 'Save location' : 'Save name'}</button></div>
      </fieldset>{managementError && <p className="form-error" role="alert">{managementError}</p>}</form>
    </dialog>
  </div>
}
