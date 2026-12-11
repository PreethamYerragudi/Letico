import { useState } from 'react'
import { currentLocation } from './teamFilters'

export default function LocationFields({ initial = {} }) {
  const [location, setLocation] = useState(initial.latitude != null ? initial : null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function locate() {
    setBusy(true)
    setError('')
    try { setLocation(await currentLocation()) }
    catch (error) { setError(error.message) }
    finally { setBusy(false) }
  }
  return <div className="location-fields">
    <label>Playing location (optional)<input name="location_name" defaultValue={initial.location_name || ''} maxLength={150} placeholder="e.g. Riverside Park courts" /></label>
    <p className="password-hint">Save your team’s public playing venue so nearby players can find you. Use your location while at the venue.</p>
    <input type="hidden" name="latitude" value={location?.latitude ?? ''} />
    <input type="hidden" name="longitude" value={location?.longitude ?? ''} />
    <div className="location-actions"><button className="button outline" type="button" disabled={busy} onClick={locate}>{busy ? 'Finding location…' : 'Use current location'}</button>{location && <button className="auth-switch" type="button" onClick={() => setLocation(null)}>Clear location</button>}</div>
    <p className="password-hint" role="status">{location ? 'Playing location selected. Save the form to make it visible to players.' : 'No coordinates set. Your team will appear without a distance.'}</p>
    {error && <p className="form-error" role="alert">{error}</p>}
  </div>
}
