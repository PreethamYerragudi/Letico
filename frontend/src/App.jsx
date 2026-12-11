import { useEffect, useRef, useState } from 'react'
import { getSession, submitAuth } from './auth'
import './App.css'
import Dashboard from './Dashboard'
import TeamPage from './TeamPage'

const sports = [
  { name: 'Football', icon: '⚽', format: '5-a-side · Outdoors', team: 'The Sunday Club', time: 'Sunday mornings', color: 'green' },
  { name: 'Basketball', icon: '🏀', format: '3-on-3 · Indoor & outdoor', team: 'After Hours Hoopers', time: 'Weekday evenings', color: 'orange' },
  { name: 'Tennis', icon: '🎾', format: 'Singles & doubles', team: 'Baseline Social', time: 'Saturday mornings', color: 'yellow' },
  { name: 'Cricket', icon: '🏏', format: 'Casual games & club teams', team: 'Weekend XI', time: 'Weekend afternoons', color: 'green' },
  { name: 'Volleyball', icon: '🏐', format: 'Indoor & beach', team: 'Good Vibes Volleyball', time: 'Thursday evenings', color: 'orange' },
  { name: 'Running', icon: '👟', format: 'Social runs · All paces', team: 'The Easy Miles Club', time: 'Saturday mornings', color: 'yellow' },
]
const Arrow = () => <span aria-hidden="true">↗</span>
function Brand() { return <a className="brand" href="#top" aria-label="Letico home"><span className="brand-mark" aria-hidden="true">l<span>↗</span></span>letico<span className="brand-period">.</span></a> }
function Court() {
  return <div className="court-scene" aria-label="Illustration of a local sports court with players">
    <div className="scene-heading"><span className="live-dot" /> GOOD GAMES. BETTER COMPANY.</div>
    <svg className="court" viewBox="0 0 580 500" role="img" aria-label="A green court with colorful player markers">
      <defs><pattern id="grain" width="8" height="8" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r=".6" fill="#fff" opacity=".12" /></pattern><filter id="shadow"><feDropShadow dx="0" dy="7" stdDeviation="5" floodOpacity=".18" /></filter></defs>
      <rect width="580" height="500" fill="#d9e4c9" />
      <path d="M0 65L580 440M0 120L580 495M110 0L580 305" stroke="#c1d0ad" strokeWidth="1" />
      <g transform="translate(290 257) rotate(-22)">
        <rect x="-201" y="-153" width="402" height="306" rx="6" fill="#386449" />
        <rect x="-180" y="-132" width="360" height="264" rx="2" fill="#527e59" stroke="#e5ead6" strokeWidth="2" />
        <path d="M0-132V132M-180-86H-108V86H-180M180-86H108V86H180M-180-42H-151V42H-180M180-42H151V42H180" fill="none" stroke="#e5ead6" strokeWidth="2" />
        <circle r="47" fill="none" stroke="#e5ead6" strokeWidth="2" /><circle r="3" fill="#e5ead6" />
        <rect x="-201" y="-153" width="402" height="306" fill="url(#grain)" />
        {[[-120,-45,'#eedb95'],[-62,66,'#eedb95'],[35,-79,'#eedb95'],[115,45,'#f1976d'],[26,47,'#f1976d'],[102,-65,'#f1976d']].map(([x,y,c],i)=><g key={i} transform={`translate(${x} ${y})`} filter="url(#shadow)"><circle r="17" fill={c} /><circle cy="-3" r="6" fill="#294835" /><path d="M-8 9Q0 0 8 9" stroke="#294835" strokeWidth="4" fill="none" strokeLinecap="round" /></g>)}
        <circle cx="-5" cy="29" r="7" fill="#fff" /><path d="M-8 26l6 5M-7 32l4-7" stroke="#294835" strokeWidth="2" />
      </g>
      <path d="M490 30v30m-15-15h30M65 397v22m-11-11h22" stroke="#7d9365" strokeWidth="2" />
    </svg>
    <div className="game-note"><span className="note-icon">⚽</span><div><strong>Your next game starts here.</strong><span>A familiar sport. A few new friends.</span></div><span className="note-arrow">↗</span></div>
    <div className="floating-label"><span className="live-dot" /> Everyone’s welcome</div>
  </div>
}
function App() {
  const [selected, setSelected] = useState('Football')
  const [mode, setMode] = useState('signup')
  const [user, setUser] = useState(null)
  const [authError, setAuthError] = useState('')
  const [sessionError, setSessionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [checkingSession, setCheckingSession] = useState(true)
  const form = useRef(null)
  useEffect(() => {
    let active = true
    getSession().then(data => {
      if (!active) return
      setUser(data.user)
      if (!data.user && (window.location.pathname === '/dashboard' || /^\/teams\/\d+\/?$/.test(window.location.pathname))) window.location.replace('/')
    })
      .catch(error => { if (active) setSessionError(error.message) })
      .finally(() => { if (active) setCheckingSession(false) })
    return () => { active = false }
  }, [])
  const dialog = useRef(null)
  const sport = sports.find(item => item.name === selected)
  function openAuth(nextMode) {
    if (user) { window.location.assign('/dashboard'); return }
    setMode(nextMode)
    setAuthError('')
    form.current?.reset()
    dialog.current.showModal()
  }
  async function handleAuth(event) {
    event.preventDefault()
    if (busy) return
    const values = Object.fromEntries(new FormData(event.currentTarget))
    setBusy(true)
    setAuthError('')
    try {
      const data = await submitAuth(mode, values)
      setUser(data.user)
      setSessionError('')
      form.current.reset()
      dialog.current.close()
      window.location.assign('/dashboard')
    } catch (error) {
      setAuthError(error.message)
    } finally { setBusy(false) }
  }
  async function handleLogout() {
    setBusy(true)
    setSessionError('')
    try {
      await submitAuth('logout')
      setUser(null)
      window.location.replace('/')
    } catch (error) { setSessionError(error.message) }
    finally { setBusy(false) }
  }
  if ((window.location.pathname === '/dashboard' || /^\/teams\/\d+\/?$/.test(window.location.pathname))) {
    if (checkingSession) return <main className="container dashboard-loading" role="status">Loading your dashboard…</main>
    if (user && window.location.pathname.startsWith('/teams/')) return <TeamPage teamId={window.location.pathname.split('/')[2]} user={user} onLogout={handleLogout} loggingOut={busy} sessionError={sessionError} />
    if (user) return <Dashboard user={user} onLogout={handleLogout} loggingOut={busy} sessionError={sessionError} />
    return <main className="container dashboard-loading"><p role="alert">{sessionError || 'Please log in to view your dashboard.'}</p><a className="button outline" href="/">Back to home</a></main>
  }
  return <>
    <a className="skip-link" href="#main">Skip to content</a>
    <header className="header" id="top"><div className="container nav"><Brand /><nav aria-label="Main navigation"><a href="#explore">Explore sports</a><a href="#community">Find your team</a><a href="#how-it-works">How it works</a></nav><div className="nav-actions" aria-live="polite">{checkingSession ? <span className="session-loading">Checking session…</span> : user ? <><a className="signed-in-user" href="/dashboard" title="Open your dashboard"><span className="user-avatar" aria-hidden="true">{user.username.charAt(0).toUpperCase()}</span><span>{user.username}</span></a><button className="button text-button" disabled={busy} onClick={handleLogout}>Log out</button></> : <><button className="button text-button" onClick={() => openAuth('login')}>Log in</button><button className="button dark small" onClick={() => openAuth('signup')}>Sign up <Arrow /></button></>}</div></div></header>
    {sessionError && <p className="container session-error" role="alert">{sessionError}</p>}
    <main id="main">
      <section className="hero container"><div className="hero-copy"><div className="eyebrow"><span className="tiny-star">✳</span> MORE THAN A GAME</div><h1>Your sport.<br />Your people.<br /><span>Your neighborhood.</span></h1><p>Find your next game and the people to play it with. Connect with local players, join a team, and make more time for the sports you love.</p><div className="hero-actions"><a className="button dark" href="#explore">Find your game <Arrow /></a><a className="plain-link" href="#how-it-works">How it works <span aria-hidden="true">↗</span></a></div><div className="hero-footnote"><span className="mini-balls" aria-hidden="true">⚽ 🏀 🎾</span><span>Every sport. Every level. Everyone.</span></div></div><Court /></section>
      <div className="values-strip"><div className="container"><span>Less scrolling. <strong>More playing.</strong></span><span>Pick-up games <i>✳</i> Local teams <i>✳</i> Friendly competition <i>✳</i> New connections</span></div></div>
      <section className="container explore section" id="explore"><div className="section-top"><div><div className="eyebrow">FIND YOUR KIND OF PLAY</div><h2>What’s your game?</h2></div><p>Stick with your favorite. Try something new.<br />There’s always room for one more.</p></div><div className="sports-grid" aria-label="Choose a sport">{sports.map(item => <button key={item.name} className={`sport-button ${selected === item.name ? 'selected' : ''}`} aria-pressed={selected === item.name} onClick={() => setSelected(item.name)}><span className="sport-icon" aria-hidden="true">{item.icon}</span><span>{item.name}</span><span className="sport-arrow" aria-hidden="true">↗</span></button>)}</div>
      <div className="community-panel" id="community"><div className={`team-art ${sport.color}`} aria-hidden="true"><span className="art-orbit" /><span className="art-sport">{sport.icon}</span><span className="art-caption">MEET. PLAY. REPEAT.</span></div><div className="team-copy" aria-live="polite"><span className="eyebrow">A TASTE OF YOUR NEXT TEAM · DEMO</span><h3>{sport.team}</h3><p>{sport.format}. A little friendly competition and a good reason to get out there.</p><div className="team-tags"><span>◷ {sport.time}</span><span>All levels welcome</span></div></div><button className="button outline" onClick={() => openAuth('signup')}>Find my team <Arrow /></button></div></section>
      <section className="how-section" id="how-it-works"><div className="container section"><div className="section-top"><div><div className="eyebrow">FROM “SOMETIME” TO GAME TIME</div><h2>Less organizing.<br />More showing up.</h2></div><p>Your next teammate might be just around<br />the corner. Here’s how to get connected.</p></div><div className="steps">{[['01','Find your people','Discover sports and players in your area who love the game as much as you do.'],['02','Make it a team','Join a local crew or bring your own. Find the right fit for your schedule and skill level.'],['03','Get out and play','Set up a friendly match, take on another team, and turn a good game into a weekly thing.']].map(([number,title,body])=><article className="step" key={number}><span className="step-number">{number} <span aria-hidden="true">↗</span></span><h3>{title}</h3><p>{body}</p></article>)}</div></div></section>
      <section className="container closing"><div className="closing-mark" aria-hidden="true">✳</div><div><h2>Good things happen<br />when we play together.</h2><p>Your next game. Your new team. It starts with hello.</p></div><button className="button dark" onClick={() => openAuth('signup')}>{user ? 'My dashboard' : 'Join Letico'} <Arrow /></button></section>
    </main>
    <footer className="container footer"><Brand /><span>Find your people. Play your game.</span><small>© {new Date().getFullYear()} Letico</small></footer>
    <dialog ref={dialog} className="auth-dialog" aria-labelledby="auth-title" onCancel={event => { if (busy) event.preventDefault() }} onClick={event => { if (!busy && event.target === dialog.current) dialog.current.close() }}>
      <button className="close-button" disabled={busy} aria-label="Close" onClick={() => dialog.current.close()}>×</button>
      <div className="eyebrow">WELCOME TO LETICO</div>
      <h2 id="auth-title">{mode === 'signup' ? 'Find your people.' : 'Welcome back.'}</h2>
      <p className="auth-intro">{mode === 'signup' ? 'Create your account and find your next game.' : 'Log in with your username and password.'}</p>
      <form ref={form} key={mode} onSubmit={handleAuth} aria-busy={busy}>
        <fieldset disabled={busy}>
          <label>Username<input name="username" autoComplete="username" maxLength={150} required placeholder="Your username" autoCapitalize="none" spellCheck={false} /></label>
          {mode === 'signup' && <label>Email address<input type="email" name="email" autoComplete="email" maxLength={254} required placeholder="you@example.com" /></label>}
          <label>Password<input type="password" name="password" autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} minLength={mode === 'signup' ? 8 : undefined} required placeholder={mode === 'signup' ? 'At least 8 characters' : 'Your password'} /></label>
          {mode === 'signup' && <p className="password-hint">Use at least 8 characters. Avoid common passwords, only numbers, or your personal details.</p>}
          <button className="button dark auth-submit" type="submit">{busy ? 'Please wait…' : mode === 'signup' ? 'Sign up' : 'Log in'} <Arrow /></button>
        </fieldset>
        {authError && <p role="alert" className="form-error">{authError}</p>}
      </form>
      <button className="auth-switch" disabled={busy} onClick={() => { setMode(mode === 'signup' ? 'login' : 'signup'); setAuthError('') }}>{mode === 'signup' ? 'Already have an account? Log in' : 'New to Letico? Sign up'}</button>
    </dialog>
  </>
}
export default App
