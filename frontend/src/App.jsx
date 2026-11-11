import { useEffect, useRef, useState } from 'react'
import './App.css'

const NAV_LINKS = [
  { label: 'Platform', href: '#platform' },
  { label: 'Features', href: '#features' },
  { label: 'Stats', href: '#stats' },
  { label: 'About', href: '#about' },
]

const TICKER_ITEMS = [
  'SR 148.2 ▲',
  'SCOUT GRADE A+',
  'xWKTS 3.4',
  'ECON 4.92 ▼',
  '2.4M DATA POINTS',
  'AVG 38.6 ▲',
  '62 TEAMS LIVE',
  'MATCHUP WIN% 71',
  'BOWLING SPEED 87mph',
  'FIELD IMPACT +9',
]

const STATS = [
  { label: 'Players Scouted', value: 8400, suffix: '+' },
  { label: 'Matches Analyzed', value: 1250, suffix: '+' },
  { label: 'Data Points Tracked', value: 2.4, suffix: 'M', decimals: 1 },
  { label: 'Teams Onboarded', value: 62, suffix: '+' },
]

const FEATURES = [
  {
    icon: IconCrosshair,
    title: 'Scouting Radar',
    desc: 'Surface high-upside talent across every league before your rivals do, ranked by projected impact.',
  },
  {
    icon: IconBarChart,
    title: 'Performance Analytics',
    desc: 'Batting, bowling, and fielding metrics broken down into trends that actually explain form.',
  },
  {
    icon: IconTrending,
    title: 'Predictive Insights',
    desc: 'Machine-learned projections for matchups, conditions, and player trajectories, updated live.',
  },
  {
    icon: IconFilm,
    title: 'Video Breakdown',
    desc: 'Frame-by-frame technique review synced to ball-tracking data for coaches and analysts.',
  },
  {
    icon: IconLayers,
    title: 'Team Builder',
    desc: 'Simulate lineups and stress-test them against real opposition data before the toss.',
  },
  {
    icon: IconPulse,
    title: 'Live Match Tracking',
    desc: 'Ball-by-ball ingestion with instant alerts when the numbers move in your favor.',
  },
]

function useOnScreen(options) {
  const ref = useRef(null)
  const [visible, setVisible] = useState(false)

  useEffect(() => {
    const el = ref.current
    if (!el) return undefined
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) {
        setVisible(true)
        observer.disconnect()
      }
    }, options)
    observer.observe(el)
    return () => observer.disconnect()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  return [ref, visible]
}

function Reveal({ children, className = '', delay = 0 }) {
  const [ref, visible] = useOnScreen({ threshold: 0.15 })
  return (
    <div
      ref={ref}
      className={`reveal ${visible ? 'is-visible' : ''} ${className}`}
      style={{ transitionDelay: `${delay}ms` }}
    >
      {children}
    </div>
  )
}

function StatCounter({ value, decimals = 0, suffix = '', label }) {
  const [ref, visible] = useOnScreen({ threshold: 0.4 })
  const [display, setDisplay] = useState(0)

  useEffect(() => {
    if (!visible) return undefined
    const duration = 1600
    const start = performance.now()
    let frame

    const tick = (now) => {
      const progress = Math.min((now - start) / duration, 1)
      const eased = 1 - (1 - progress) ** 3
      setDisplay(value * eased)
      if (progress < 1) frame = requestAnimationFrame(tick)
    }

    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [visible, value])

  return (
    <div className="stat" ref={ref}>
      <div className="stat-value">
        {display.toFixed(decimals)}
        <span className="stat-suffix">{suffix}</span>
      </div>
      <div className="stat-label">{label}</div>
    </div>
  )
}

function IconCrosshair() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
      <circle cx="12" cy="12" r="8" />
      <circle cx="12" cy="12" r="2.4" />
      <path strokeLinecap="round" d="M12 2v4M12 18v4M2 12h4M18 12h4" />
    </svg>
  )
}

function IconBarChart() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 20V10M12 20V4M20 20v-7" />
      <path d="M2 20h20" />
    </svg>
  )
}

function IconTrending() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 17l6-6 4 4 8-8" />
      <path d="M15 7h6v6" />
    </svg>
  )
}

function IconFilm() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <path d="M9 4v16M15 4v16M3 9h6M15 9h6M3 15h6M15 15h6" />
    </svg>
  )
}

function IconLayers() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3l9 5-9 5-9-5 9-5z" />
      <path d="M3 13l9 5 9-5" />
    </svg>
  )
}

function IconPulse() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2 12h4l2-7 4 14 3-10 2 3h5" />
    </svg>
  )
}

function CricketBall({ className = '' }) {
  return (
    <div className={`ball ${className}`}>
      <svg viewBox="0 0 200 200" className="ball-seam">
        <ellipse cx="100" cy="100" rx="86" ry="40" transform="rotate(28 100 100)" />
        <ellipse cx="100" cy="100" rx="86" ry="40" transform="rotate(-28 100 100)" />
      </svg>
      <div className="ball-shine" />
    </div>
  )
}

function Navbar() {
  const [scrolled, setScrolled] = useState(false)

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 12)
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  return (
    <header className={`navbar ${scrolled ? 'is-scrolled' : ''}`}>
      <div className="navbar-inner">
        <a className="brand" href="#top">
          <CricketBall className="brand-ball" />
          <span className="brand-name">
            LETICO<span className="brand-dot">.</span>
          </span>
        </a>

        <nav className="nav-links">
          {NAV_LINKS.map((link) => (
            <a key={link.href} href={link.href}>
              {link.label}
            </a>
          ))}
        </nav>

        <div className="nav-actions">
          <button type="button" className="btn btn-ghost">
            Log In
          </button>
          <button type="button" className="btn btn-primary">
            Sign Up
          </button>
        </div>
      </div>
    </header>
  )
}

function Hero() {
  return (
    <section className="hero" id="top">
      <div className="hero-bg" aria-hidden="true">
        <div className="grid-overlay" />
        <div className="glow-blob" />
        <div className="scanline" />
      </div>

      <div className="hero-inner">
        <Reveal className="hero-copy">
          <span className="eyebrow">
            <span className="eyebrow-dot" />
            NOW SCOUTING &middot; UNITED STATES CRICKET
          </span>
          <h1>
            The Scouting &amp; Analytics
            <br />
            Layer for <span className="text-accent">US Cricket</span>.
          </h1>
          <p className="hero-sub">
            Letico turns raw match footage and ball-by-ball data into scouting
            grades, performance trends, and predictive insight &mdash; built
            for coaches, scouts, and franchises moving fast.
          </p>
          <div className="hero-actions">
            <button type="button" className="btn btn-primary btn-lg">
              Sign Up Free
            </button>
            <a className="btn btn-ghost btn-lg" href="#features">
              See the Platform
            </a>
          </div>
        </Reveal>

        <Reveal className="hero-visual" delay={150}>
          <div className="viewfinder" aria-hidden="true">
            <span className="vf-corner vf-tl" />
            <span className="vf-corner vf-tr" />
            <span className="vf-corner vf-bl" />
            <span className="vf-corner vf-br" />
          </div>
          <div className="radar-ring ring-1" />
          <div className="radar-ring ring-2" />
          <div className="radar-ring ring-3" />
          <CricketBall className="hero-ball" />

          <div className="data-chip chip-1">
            <span className="chip-label">STRIKE RATE</span>
            <span className="chip-value">142.8</span>
          </div>
          <div className="data-chip chip-2">
            <span className="chip-label">SCOUT GRADE</span>
            <span className="chip-value">A+</span>
          </div>
          <div className="data-chip chip-3">
            <span className="chip-label">ECONOMY</span>
            <span className="chip-value">4.91</span>
          </div>
        </Reveal>
      </div>

      <div className="ticker" aria-hidden="true">
        <div className="ticker-track">
          {[...TICKER_ITEMS, ...TICKER_ITEMS].map((item, i) => (
            <span className="ticker-item" key={`${item}-${i}`}>
              {item}
            </span>
          ))}
        </div>
      </div>
    </section>
  )
}

function Stats() {
  return (
    <section className="stats" id="stats">
      <div className="section-inner">
        <div className="stats-grid">
          {STATS.map((stat, i) => (
            <Reveal key={stat.label} delay={i * 100}>
              <StatCounter {...stat} />
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  )
}

function Features() {
  return (
    <section className="features" id="features">
      <div className="section-inner">
        <Reveal className="section-head">
          <span className="eyebrow eyebrow-static">PLATFORM</span>
          <h2 className="section-title">
            Everything you need to find, track, and build a winning roster.
          </h2>
        </Reveal>

        <div className="features-grid" id="platform">
          {FEATURES.map((feature, i) => {
            const Icon = feature.icon
            return (
              <Reveal key={feature.title} delay={(i % 3) * 90}>
                <div className="feature-card">
                  <div className="feature-icon">
                    <Icon />
                  </div>
                  <h3>{feature.title}</h3>
                  <p>{feature.desc}</p>
                </div>
              </Reveal>
            )
          })}
        </div>
      </div>
    </section>
  )
}

function CtaBanner() {
  return (
    <section className="cta" id="about">
      <div className="section-inner">
        <Reveal className="cta-panel">
          <div className="cta-copy">
            <h2 className="section-title">Ready to scout your next signing?</h2>
            <p>
              Join the teams already using Letico to find and develop talent
              across the US cricket pipeline.
            </p>
          </div>
          <div className="cta-actions">
            <button type="button" className="btn btn-primary btn-lg">
              Sign Up Free
            </button>
            <button type="button" className="btn btn-ghost btn-lg">
              Log In
            </button>
          </div>
        </Reveal>
      </div>
    </section>
  )
}

function Footer() {
  return (
    <footer className="footer">
      <div className="section-inner footer-inner">
        <a className="brand" href="#top">
          <CricketBall className="brand-ball" />
          <span className="brand-name">
            LETICO<span className="brand-dot">.</span>
          </span>
        </a>
        <p className="footer-tagline">
          The scouting &amp; analytics layer for US cricket.
        </p>
        <p className="footer-copy">
          &copy; {new Date().getFullYear()} Letico. All rights reserved.
        </p>
      </div>
    </footer>
  )
}

function App() {
  return (
    <>
      <Navbar />
      <main>
        <Hero />
        <Stats />
        <Features />
        <CtaBanner />
      </main>
      <Footer />
    </>
  )
}

export default App
