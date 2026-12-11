import { actionLabels, matchActions } from './matchActions'

const browserZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC'
const zones = ['UTC', ...(typeof Intl.supportedValuesOf === 'function' ? Intl.supportedValuesOf('timeZone') : ['America/Indiana/Indianapolis', 'America/New_York', 'Europe/London', 'Asia/Kolkata'])]

export function ScheduleFields({ initial, venue = '' }) {
  return <>
    <label>Match date<input name="match_date" type="date" required defaultValue={initial?.match_date || ''} /></label>
    <label>Start time<input name="match_time" type="time" required defaultValue={initial?.match_time || '18:00'} /></label>
    <label>Timezone<input name="match_timezone" list="match-timezones" required maxLength={100} defaultValue={initial?.match_timezone || browserZone()} placeholder="America/Indiana/Indianapolis" /></label>
    <label>Duration (minutes)<input name="duration_minutes" type="number" min="15" max="1440" step="1" required defaultValue={initial?.duration_minutes || 90} /></label>
    <label>Match venue / address<input name="venue" required maxLength={250} defaultValue={initial?.venue || venue} placeholder="Park, court or field and address" /></label>
  </>
}

export function TimezoneOptions() {
  return <datalist id="match-timezones">{zones.map(zone => <option key={zone} value={zone} />)}</datalist>
}

export function ScheduleSummary({ schedule }) {
  if (!schedule) return <p>Time and venue need to be agreed before acceptance.</p>
  return <p>{schedule.match_date} at {schedule.match_time} ({schedule.match_timezone}) · {schedule.duration_minutes} minutes<br />{schedule.venue}</p>
}

export function MatchCard({ item, isLeader, saving, onAction }) {
  return <article className="match-card">
    <div className="match-card-heading"><strong>vs {item.opponent}</strong><span>{item.direction} · {item.status}</span></div>
    <ScheduleSummary schedule={item.schedule} />
    {item.proposed_schedule && <div className="schedule-proposal"><strong>{item.proposal_from_us ? 'Your proposed change' : 'Opponent’s proposed change'}</strong><ScheduleSummary schedule={item.proposed_schedule} />{item.status === 'accepted' && <p>The original booking remains confirmed until both teams agree.</p>}</div>}
    <div className="match-actions">{matchActions(item, isLeader).map(action => <button key={action} className={`button ${action === 'cancel' ? 'danger-outline' : 'outline'}`} disabled={saving} onClick={() => onAction(item, action)}>{actionLabels[action]}</button>)}</div>
  </article>
}
