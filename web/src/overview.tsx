import { useEffect, useState } from 'react'
import {
  Activity, ArrowDownToLine, ArrowUpRight, CalendarDays, CheckCircle2,
  CircleAlert, ClipboardList, FlaskConical, Package, Truck,
} from 'lucide-react'
import { api } from './api'

type Snapshot = {
  counts: { booked: number; collected: number; cancelled: number; in_transit: number; holds: number; published: number }
  trend: { date: string; total: number; collected: number }[]
  start: string
  end: string
}

type Totals = { appointments: number; unassigned: number; in_transit: number; holds: number; published: number }
type Destination = { label: string; page: string; description: string; icon: typeof Activity }

const displayDate = (value: string) => new Intl.DateTimeFormat(undefined, {
  month: 'short', day: 'numeric', timeZone: 'UTC',
}).format(new Date(value + 'T12:00:00Z'))

const number = (value?: number) => value === undefined ? '—' : new Intl.NumberFormat().format(value)

const cards = [
  { key: 'appointments', label: 'Appointments', icon: CalendarDays, color: 'indigo' },
  { key: 'unassigned', label: 'Awaiting assignment', icon: ClipboardList, color: 'blue' },
  { key: 'in_transit', label: 'In transit', icon: Truck, color: 'cyan' },
  { key: 'holds', label: 'Quality holds', icon: CircleAlert, color: 'amber' },
  { key: 'published', label: 'Published reports', icon: CheckCircle2, color: 'green' },
] as const

export function Overview({ version, role, pages, navigate }: {
  version: number; role: string; pages: string[]; navigate: (page: string) => void
}) {
  const [totals, setTotals] = useState<Totals>()
  const [snapshot, setSnapshot] = useState<Snapshot>()
  const [problem, setProblem] = useState('')
  const [days, setDays] = useState(14)

  useEffect(() => {
    let active = true
    const formatDay = (day: Date) => day.toISOString().slice(0, 10)
    const now = new Date()
    const start = new Date(now)
    const end = new Date(now)
    start.setUTCDate(start.getUTCDate() - days)
    end.setUTCDate(end.getUTCDate() + 7)
    const search = new URLSearchParams({ start: formatDay(start), end: formatDay(end) })

    const load = async () => {
      try {
        const [overview, analytics] = await Promise.all([
          api<Totals>('overview'), api<Snapshot>('analytics?' + search),
        ])
        if (active) { setTotals(overview); setSnapshot(analytics); setProblem('') }
      } catch (error) {
        if (active) setProblem(error instanceof Error ? error.message : 'The overview could not be refreshed.')
      }
    }
    load()
    const timer = window.setInterval(load, 12000)
    return () => { active = false; clearInterval(timer) }
  }, [days, version])

  const destinations: Destination[] = [
    { label: 'Visit queue', page: 'appointments', description: 'Review appointments and specimen progress.', icon: ClipboardList },
    { label: 'Sensor readings', page: 'telemetry', description: 'Review simulated readings and active holds.', icon: Activity },
    { label: 'Operations analytics', page: 'analytics', description: 'Compare service volume and turnaround.', icon: FlaskConical },
  ]
  const dateEntries = snapshot?.trend ?? []
  const max = Math.max(1, ...dateEntries.map(day => day.total))
  const chartEntries = dateEntries
  const collected = snapshot?.counts.collected
  const total = snapshot?.counts.booked
  const cancelled = snapshot?.counts.cancelled
  const completion = total !== undefined && collected !== undefined && cancelled !== undefined && total > cancelled
    ? Math.round(100 * collected / (total - cancelled)) : undefined
  const remaining = total !== undefined && collected !== undefined && cancelled !== undefined
    ? Math.max(0, total - collected - cancelled) : undefined

  return <div className="overview-view">
    {problem && <p className="error" role="alert">{problem}</p>}
    <section className="hero-panel">
      <div><span className="hero-kicker"><Activity size={15}/> Operations workspace</span>
        <h2>See where every visit stands.</h2>
        <p>Review the appointment queue, specimen handovers, and laboratory results across your workspace.</p>
      </div>
      <div className="hero-actions">
        <button className="hero-primary" onClick={() => navigate('appointments')}>Open visit queue <ArrowUpRight size={17}/></button>
        {role !== 'lab' && <a className="hero-secondary" href="/api/export" aria-label="Export operational CSV"><ArrowDownToLine size={17}/></a>}
      </div>
    </section>

    <section className="kpi-grid" aria-label="Current workspace totals">
      {cards.map(({ key, label, icon: Icon, color }) =>
        <article className="kpi" key={key}><div className={'kpi-icon '+color}><Icon size={20}/></div>
          <span>{label}</span><strong>{number(totals?.[key])}</strong>
        </article>)}
    </section>

    <div className="overview-grid">
      <section className="panel activity-panel">
        <div className="panel-heading"><div><h2>Appointment activity</h2>
          <p>{snapshot ? `${displayDate(snapshot.start)} to ${displayDate(snapshot.end)} · UTC` : 'By scheduled date'}</p></div>
          <label className="range-picker"><span className="sr-only">Activity date range</span>
            <select value={days} onChange={event => { setSnapshot(undefined); setDays(Number(event.target.value)) }}>
              <option value={14}>14-day lookback</option><option value={30}>30-day lookback</option>
            </select>
          </label>
        </div>
        <div className="chart-legend"><span><i/> Scheduled</span><span><i/> Collected</span></div>
        {chartEntries.length ? <div className="activity-chart" aria-label="Scheduled and collected visits by day">
          {chartEntries.map(({date,total,collected}) => <div className="chart-group" key={date} title={`${displayDate(date)}: ${total} scheduled, ${collected} collected`}>
            <div className="chart-columns" aria-label={`${displayDate(date)}, ${total} scheduled and ${collected} collected`}>
              <i style={{height:`${100*total/max}%`}}/><i style={{height:`${100*collected/max}%`}}/>
            </div>
            <time dateTime={date}>{displayDate(date)}</time>
          </div>)}
        </div> : <div className="chart-empty"><CalendarDays size={28}/><strong>{snapshot ? 'No appointments in this period' : 'Loading activity'}</strong>
          {snapshot && <button onClick={() => navigate('appointments')}>View appointment queue</button>}
        </div>}
      </section>

      <section className="panel completion-panel">
        <div className="panel-heading"><div><h2>Collection progress</h2><p>Selected activity period</p></div><Package size={21}/></div>
        <div className="completion-figure" style={{background: `conic-gradient(var(--accent) ${completion ?? 0}%, var(--surface-alt) 0)`}}>
          <div><strong>{completion === undefined ? '—' : completion+'%'}</strong><span>Completed</span></div>
        </div>
        <dl className="completion-items">
          <div><dt><i/>Collected</dt><dd>{number(collected)}</dd></div>
          <div><dt><i/>Open visits</dt><dd>{number(remaining)}</dd></div>
          <div><dt><i/>Cancelled</dt><dd>{number(cancelled)}</dd></div>
        </dl>
      </section>
    </div>

    <section className="work-links" aria-label="Workflow shortcuts">
      {destinations.filter(link => pages.includes(link.page)).map(({label,page,description,icon:Icon}) =>
        <button key={page} onClick={() => navigate(page)} className="work-link">
          <span className="work-icon"><Icon size={20}/></span>
          <span><strong>{label}</strong><small>{description}</small></span><ArrowUpRight size={17}/>
        </button>)}
    </section>
  </div>
}
