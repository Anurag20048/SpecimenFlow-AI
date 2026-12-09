import { useEffect, useRef, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, CalendarDays, LayoutDashboard, LogOut, Map, Radio, Settings, Bell, ChartNoAxesCombined, BrainCircuit, Search, Menu, ChevronRight, ArrowRight, X, PanelTop, ArrowDownToLine, CalendarCheck, ShieldCheck, TestTubeDiagonal } from 'lucide-react'
import { api } from './api'
import { Analytics, Models } from './insights'
import { Overview } from './overview'
import './style.css'

type Session = {username:string;role:string;organization:string}
type Slot = {id:number;start:string;remaining:number}
type Option = {id:number;name:string}
type Directory = {slots:Slot[];services:Option[];devices:Option[];collectors:Option[]}
type Visit = {id:string;service:string;start:string;state:string;collector:string|null;consent:boolean;x:number;y:number;barcode:string|null;stage:string|null;hold:boolean;result:string|null;published:boolean}
type Detail = {appointment:Visit;timeline:{kind:string;at:string;detail?:string}[]}
type Reading = {device__name:string;at:string;value:number;humidity:number}
type Monitoring = {readings:Reading[];missing:string[];holds:number}
type Route = {baseline:number;distance:number;units:string;stops:{id:string;start:string;x:number;y:number}[]}
const labels:Record<string,string>={patient:'Patient',collector:'Phlebotomist',dispatch:'Dispatch',lab:'Laboratory',quality:'Quality assurance',admin:'Administration'}
const views = [
  {id:'overview',label:'Overview',icon:LayoutDashboard,roles:['admin','dispatch','lab','quality']},
  {id:'analytics',label:'Analytics',icon:ChartNoAxesCombined,roles:['admin','dispatch','lab','quality']},
  {id:'models',label:'Model lab',icon:BrainCircuit,roles:['admin','dispatch','quality']},
  {id:'appointments',label:'Appointments',icon:CalendarDays,roles:Object.keys(labels)},
  {id:'routes',label:'Route planner',icon:Map,roles:['collector','dispatch','admin']},
  {id:'telemetry',label:'Sensor monitor',icon:Radio,roles:['quality','admin']},
  {id:'directory',label:'Directory',icon:Settings,roles:['admin']},
  {id:'notifications',label:'Notifications',icon:Bell,roles:['patient']},
]
const when = (text:string) => new Date(text).toLocaleString()
const title = (text:string) => text.replaceAll('_',' ').replace(/^./, letter=>letter.toUpperCase())
const display = (value:unknown) => value instanceof Error ? value.message : String(value)
const options = (values:Option[])=>values.map(item=><option key={item.id} value={item.id}>{item.name}</option>)

function useData<T>(path:string, revision:number, interval?:number) {
  const [data,setData]=useState<T>()
  const [error,setError]=useState('')
  useEffect(()=>{
    let active = true
    const load=()=>api<T>(path).then(value=>{if(active) {setData(value);setError('')}}).catch(error=>{if(active)setError(display(error))})
    load()
    const timer=interval ? window.setInterval(load,interval) : undefined
    return ()=>{active=false;clearInterval(timer)}
  },[path,revision,interval])
  return {data,error}
}

function Panel({name,children}:{name:string;children:ReactNode}) {
  return <section className="panel"><h2>{name}</h2>{children}</section>
}
function Notice({text}:{text:string}) {return text ? <p className="error" role="alert">{text}</p>:null}
function Select({name,label,children,required=true}:{name:string;label:string;children:ReactNode;required?:boolean}) {
  return <label>{label}<select name={name} aria-label={label} required={required}><option value="">Select…</option>{children}</select></label>
}
function Submit({children,send,label}:{children:ReactNode;send:(data:FormData)=>Promise<unknown>;label:string}) {
  const [error,setError]=useState('')
  const [pending,setPending]=useState(false)
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form=event.currentTarget
    setError('');setPending(true)
    try {await send(new FormData(form));form.reset()}
    catch(error){setError(display(error))}
    finally{setPending(false)}
  }
  return <form onSubmit={submit}>{children}<Notice text={error}/><button className="primary" disabled={pending}>{pending?'Saving…':label}</button></form>
}
function Login({complete}:{complete:(session:Session)=>void}) {
  return <main className="login">
    <section className="welcome">
      <div className="brand"><span className="brand-mark"><Activity size={21}/></span> SpecimenFlow AI</div>
      <div className="login-copy"><h1>From collection to result.</h1>
        <p>One workspace for managing visits, tracking custody, and reviewing laboratory workflows.</p></div>
      <div className="login-steps" aria-label="Operational workflow">
        <div><span><CalendarCheck size={23}/></span><strong>Appointment</strong><small>Schedule and assign</small></div>
        <ArrowRight size={17}/>
        <div><span><ShieldCheck size={23}/></span><strong>Custody</strong><small>Track each handover</small></div>
        <ArrowRight size={17}/>
        <div><span><TestTubeDiagonal size={23}/></span><strong>Laboratory</strong><small>Review and publish</small></div>
      </div>
    </section>
    <section className="login-form"><span className="sign-in-mark"><Activity size={25}/></span><h2>Sign in</h2><p>Enter your workspace account to continue.</p>
      <Submit label="Sign in" send={async data=>{await api('csrf');await api('login',Object.fromEntries(data));complete(await api('session'))}}>
        <label>Username<input name="username" required autoComplete="username" placeholder="Your username"/></label>
        <label>Password<input name="password" type="password" required autoComplete="current-password" placeholder="Your password"/></label>
      </Submit>
    </section>
  </main>
}
const stage=(item:Visit)=>item.hold?'Quality hold':title(item.stage??item.state)
function Visits({role,revision,changed,directory}:{role:string;revision:number;changed:()=>void;directory?:Directory}) {
  const {data,error}=useData<Visit[]>('appointments',revision,5000)
  const [selected,select]=useState('')
  const [query,setQuery]=useState('')
  const [status,setStatus]=useState('')
  const [order,setOrder]=useState('newest')
  const needle=query.trim().toLowerCase()
  const visible=(data??[]).filter(item=>(!status||stage(item)===status)&&
    (!needle||[item.service,item.id,item.collector,item.barcode].some(value=>value?.toLowerCase().includes(needle))))
    .sort((left,right)=>order==='oldest'?left.start.localeCompare(right.start):right.start.localeCompare(left.start))
  function inspect(id:string) {
    select(id)
    window.requestAnimationFrame(()=>document.getElementById('visit-detail')?.scrollIntoView({block:'nearest'}))
  }
  return <><Notice text={error}/><div className={role==='patient'?'layout queue-layout':'queue-layout'}>
    <Panel name="Appointment queue">
      {!!data?.length&&<div className="queue-toolbar">
        <label className="queue-search"><span className="sr-only">Search appointments</span><Search size={16}/><input type="search" placeholder="Search service, collector, or ID" value={query} onChange={event=>setQuery(event.target.value)}/></label>
        <label><span className="sr-only">Appointment status</span><select value={status} onChange={event=>setStatus(event.target.value)}>
          <option value="">All statuses</option>{[...new Set(data.map(stage))].sort().map(value=><option key={value}>{value}</option>)}</select></label>
        <label><span className="sr-only">Appointment sort order</span><select value={order} onChange={event=>setOrder(event.target.value)}>
          <option value="newest">Latest scheduled</option><option value="oldest">Earliest scheduled</option></select></label>
      </div>}
      {visible.length?<div className="table"><table><thead><tr><th>Service</th><th>Scheduled</th><th>Status</th><th>Collector</th><th><span className="sr-only">Actions</span></th></tr></thead><tbody>
      {visible.map(item=><tr className={selected===item.id?'selected-row':''} key={item.id}><td><strong>{item.service}</strong><small className="row-reference">{item.id.slice(0,8).toUpperCase()}</small></td><td>{when(item.start)}</td><td><span className={item.hold?'badge hold':'badge'}>{stage(item)}</span></td><td>{item.collector??'—'}</td><td><button className="inspect-button" onClick={()=>inspect(item.id)}>Inspect <ChevronRight size={14}/></button></td></tr>)}
    </tbody></table><p className="record-count">{visible.length} {visible.length===1?'record':'records'}</p></div>:
      <div className="chart-empty"><CalendarDays size={26}/><strong>{data?(data.length?'No matching appointments':'No appointments yet'):'Loading appointments'}</strong>
        {!!data?.length&&<button onClick={()=>{setQuery('');setStatus('')}}>Clear filters</button>}
      </div>}</Panel>
    {role==='patient'&&<Panel name="Book an appointment"><Submit label="Book appointment" send={async fields=>{
      await api('appointments',{service:Number(fields.get('service')),slot:Number(fields.get('slot')),x:Number(fields.get('x')),y:Number(fields.get('y'))});changed()
    }}><Select name="service" label="Service">{options(directory?.services??[])}</Select><Select name="slot" label="Available slot">{directory?.slots.filter(s=>s.remaining>0).map(s=><option key={s.id} value={s.id}>{when(s.start)} · {s.remaining} free</option>)}</Select>
      <div className="form-grid"><label>Demo grid X<input name="x" type="number" min="0" max="99" required defaultValue="18"/></label><label>Demo grid Y<input name="y" type="number" min="0" max="99" required defaultValue="24"/></label></div></Submit></Panel>}
  </div>{selected&&<div id="visit-detail"><VisitDetail key={selected} id={selected} role={role} revision={revision} changed={changed} directory={directory}/></div>}</>
}
type Action = {id:string;label:string;fields?:ReactNode;confirm?:boolean}
function VisitDetail({id,role,revision,changed,directory}:{id:string;role:string;revision:number;changed:()=>void;directory?:Directory}) {
  const {data,error}=useData<Detail>('appointments/'+id,revision,5000)
  if(!data)return <Panel name="Appointment detail"><Notice text={error}/></Panel>
  const item=data.appointment
  const actions:Action[]=[]
  const note=(label:string)=><label>{label}<textarea name="note" required maxLength={300}/></label>
  if(role==='patient'&&['booked','assigned'].includes(item.state)){
    if(!item.consent)actions.push({id:'consent',label:'Confirm synthetic consent'})
    actions.push({id:'reschedule',label:'Reschedule',fields:<Select name="slot" label="New slot">{directory?.slots.filter(s=>s.remaining>0&&s.start!==item.start).map(s=><option key={s.id} value={s.id}>{when(s.start)}</option>)}</Select>})
    actions.push({id:'cancel',label:'Cancel appointment',confirm:true})
  }
  if(role==='dispatch'&&['booked','assigned'].includes(item.state))actions.push({id:'assign',label:'Assign collector',fields:<Select name="collector" label="Collector (optional, leave blank for automatic)" required={false}>{options(directory?.collectors??[])}</Select>})
  if(role==='collector'&&item.state==='assigned'&&item.consent)actions.push({id:'collect',label:'Register collection',fields:<>
    <label>Scanned demo barcode (optional)<input name="barcode" pattern="SF-[A-Z0-9]{6,28}"/></label>
    <label className="checkbox"><input name="verified" type="checkbox" required/> Synthetic patient identity verified</label></>})
  if(role==='collector'&&item.stage==='collected')actions.push({id:'handover',label:'Confirm transport handover',fields:<Select name="device" label="Monitoring device">{options(directory?.devices??[])}</Select>})
  if(role==='lab'&&item.stage==='transporting')actions.push({id:'receive',label:'Receive specimen',fields:<label>Scan or enter barcode<input name="barcode" required pattern="SF-[A-Z0-9]{6,28}"/></label>})
  if(role==='lab'&&item.stage==='received'){
    if(!item.hold)actions.push({id:'accept',label:'Accept specimen'})
    actions.push({id:'reject',label:'Reject specimen',fields:note('Rejection reason'),confirm:true})
  }
  if(role==='lab'&&item.stage==='accepted'&&!item.published)actions.push({id:'draft',label:'Save synthetic result',fields:note('Synthetic result')})
  if(role==='quality'&&item.stage==='received'&&item.hold)actions.push({id:'release',label:'Release hold',fields:note('Quality decision justification'),confirm:true})
  if(role==='quality'&&item.stage==='accepted'&&item.result&&!item.published)actions.push({id:'publish',label:'Publish result',confirm:true})
  return <div className={actions.length?"layout":"single-detail"}><Panel name="Appointment detail"><Notice text={error}/><p><strong>{item.service}</strong> · {when(item.start)}</p><p>{stage(item)} {item.barcode&&<code>{item.barcode}</code>}</p>
    {item.result&&<p className="result">{item.result}</p>}
    <ol className="timeline">{data.timeline.map((entry,index)=><li key={index}><b>{title(entry.kind)}</b><time>{when(entry.at)}</time>{entry.detail&&<small>{entry.detail}</small>}</li>)}</ol></Panel>
    {actions.length>0&&<Panel name="Available actions">{actions.map(action=><Submit key={action.id} label={action.label} send={async fields=>{
      if(action.confirm&&!window.confirm(action.label+'?'))return
      const payload:Record<string,unknown>={action:action.id}
      for(const key of ['collector','slot','device'])if(fields.get(key))payload[key]=Number(fields.get(key))
      for(const key of ['note','barcode'])if(fields.get(key))payload[key]=fields.get(key)
      if(fields.has('verified'))payload.verified=true
      await api('appointments/'+id,payload);changed()
    }}>{action.fields}</Submit>)}</Panel>}</div>
}
function TelemetryPage({revision,changed,directory}:{revision:number;changed:()=>void;directory?:Directory}){
  const {data,error}=useData<Monitoring>('telemetry',revision,5000)
  return <div className="layout"><Panel name="Sensor readings"><Notice text={error}/>
    {!!data?.missing.length&&<p className="error">No recent reading: {data.missing.join(', ')}</p>}
    <p>Active quality holds <strong>{data?.holds??'—'}</strong></p>
    <div className="table"><table><thead><tr><th>Device</th><th>Recorded</th><th>Simulated value</th><th>Humidity</th></tr></thead><tbody>{data?.readings.map((r,index)=><tr key={index}><td>{r.device__name}</td><td>{when(r.at)}</td><td>{r.value}</td><td>{r.humidity}%</td></tr>)}</tbody></table></div>
    {data&&!data.readings.length&&<p className="empty">No readings yet.</p>}</Panel>
    <Panel name="Send synthetic reading"><Submit label="Record reading" send={async fields=>{
      await api('telemetry',{device:Number(fields.get('device')),value:Number(fields.get('value')),humidity:Number(fields.get('humidity')),sample:crypto.randomUUID()});changed()
    }}><Select name="device" label="Device">{options(directory?.devices??[])}</Select><label>Simulated sensor value<input type="number" name="value" min="-100" max="150" required defaultValue="50"/></label>
      <label>Simulated humidity<input type="number" name="humidity" min="0" max="100" required defaultValue="42"/></label></Submit></Panel></div>
}
function DirectoryPage({directory,changed}:{directory?:Directory;changed:()=>void}){
  const [kind,setKind]=useState('service')
  return <div className="layout"><Panel name="Current directory"><p>{directory?.services.length??0} active services</p><ul>{directory?.services.map(v=><li key={v.id}>{v.name}</li>)}</ul>
    <p>{directory?.devices.length??0} active devices</p><ul>{directory?.devices.map(v=><li key={v.id}>{v.name}</li>)}</ul>
    <p>{directory?.slots.length??0} future slots</p></Panel><Panel name="Add directory record">
    <label>Record type<select value={kind} onChange={event=>setKind(event.target.value)}>{['service','device','slot','account'].map(value=><option key={value}>{value}</option>)}</select></label>
    <Submit key={kind} label="Create record" send={async fields=>{
      const data:Record<string,unknown>={kind,...Object.fromEntries(fields)}
      if(kind==='slot'){data.start=new Date(String(data.start)).toISOString();data.capacity=Number(data.capacity)}
      await api('directory',data);changed()
    }}>{kind==='slot'?<><label>Start time<input type="datetime-local" name="start" required/></label><label>Capacity<input type="number" name="capacity" min="1" max="100" required/></label></>:<label>{kind==='account'?'Username':'Name'}<input name="name" required maxLength={80}/></label>}
    {kind==='account'&&<><Select name="role" label="Role">{Object.entries(labels).map(([value,label])=><option value={value} key={value}>{label}</option>)}</Select><label>Initial password<input type="password" name="password" minLength={14} required autoComplete="new-password"/></label></>}</Submit>
    </Panel></div>
}
function Routes({revision}:{revision:number}){
  const {data,error}=useData<Route>('routes',revision,5000)
  return <Panel name="Scheduled stops"><Notice text={error}/>{data&&<p>Baseline {data.baseline} · route {data.distance} {data.units}</p>}
    {!data?.stops.length?<p className="empty">No assigned stops.</p>:<ol className="timeline">{data.stops.map(stop=><li key={stop.id}>{when(stop.start)} · Grid ({stop.x}, {stop.y})</li>)}</ol>}</Panel>
}
function Notifications({revision}:{revision:number}){
  const {data,error}=useData<{id:number;text:string;at:string}[]>('notifications',revision,5000)
  return <Panel name="Patient notifications"><Notice text={error}/>{data?.length?<ol className="timeline">{data.map(item=><li key={item.id}>{item.text}<time>{when(item.at)}</time></li>)}</ol>:<p className="empty">No notifications yet.</p>}</Panel>
}
const pageDescriptions:Record<string,string>={
  analytics:'Explore service volume, collection outcomes, and laboratory turnaround.',
  models:'Run forecasts and score simulated operating conditions.',
  appointments:'Manage visits and follow specimens from booking to publication.',
  routes:'Review assigned stops and compare the scheduled route.',
  telemetry:'Track device readings and investigate simulated exceptions.',
  directory:'Manage workspace accounts, services, devices, and appointment slots.',
  notifications:'Review appointment and report updates.',
}

function Workspace({session,logout}:{session:Session;logout:()=>void}){
  const navigation=views.filter(item=>item.roles.includes(session.role))
  const [location,setLocation]=useState(window.location.hash.slice(1))
  const active=navigation.find(item=>item.id===location)??navigation[0]
  const chosen=active.id
  const [revision,update]=useState(0)
  const [issue,setIssue]=useState('')
  const [drawer,setDrawer]=useState(false)
  const [query,setQuery]=useState('')
  const quick=useRef<HTMLDialogElement>(null)
  const search=useRef<HTMLInputElement>(null)
  const {data:directory,error}=useData<Directory>('directory',revision,10000)
  const changed=()=>update(value=>value+1)
  const choose=(id:string)=>{
    if(window.location.hash!==`#${id}`)window.location.hash=id
    setLocation(id);setDrawer(false)
    quick.current?.close()
  }
  const launchSearch=()=>{
    if(quick.current?.open)return
    setQuery('')
    quick.current?.showModal()
    search.current?.focus()
  }
  useEffect(()=>{
    const sync=()=>{setLocation(window.location.hash.slice(1));setDrawer(false)}
    const shortcut=(event:KeyboardEvent)=>{
      if(event.key==='Escape')setDrawer(false)
      if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'){
        event.preventDefault();launchSearch()
      }
    }
    window.addEventListener('hashchange',sync)
    window.addEventListener('keydown',shortcut)
    return ()=>{window.removeEventListener('hashchange',sync);window.removeEventListener('keydown',shortcut)}
  },[])
  const matches=navigation.filter(item=>item.label.toLowerCase().includes(query.trim().toLowerCase()))
  const signout=async()=>{
    try {await api('logout',{});window.history.replaceState(null,'',window.location.pathname+window.location.search);logout()}
    catch(error){setIssue(display(error))}
  }
  const sections=[
    {label:'Workspace',ids:['overview','appointments','routes','telemetry']},
    {label:'Intelligence',ids:['analytics','models']},
    {label:'Administration',ids:['directory','notifications']},
  ]
  return <div className="shell"><a className="skip-link" href="#workspace-main" onClick={event=>{event.preventDefault();document.getElementById("workspace-main")?.focus()}}>Skip to workspace</a>
    {drawer&&<button className="drawer-backdrop" aria-hidden="true" tabIndex={-1} onClick={()=>setDrawer(false)}/>}
    <aside className={drawer?'sidebar drawer-open':'sidebar'} id="workspace-navigation">
      <div className="brand"><span className="brand-mark"><Activity size={21}/></span><span>SpecimenFlow AI</span>
        <button className="drawer-close icon-button" aria-label="Close navigation" onClick={()=>setDrawer(false)}><X size={16}/></button></div>
      <div className="tenant"><span className="tenant-icon"><PanelTop size={17}/></span><div>
        <strong>{session.organization}</strong><small>{labels[session.role]} portal</small></div></div>
      <nav aria-label="Workspace pages">{sections.map(section=>{
        const links=navigation.filter(item=>section.ids.includes(item.id))
        return links.length?<div className="nav-group" key={section.label}><span className="nav-caption">{section.label==='Administration'&&session.role==='patient'?'Account':section.label}</span>
          {links.map(({id,label,icon:Icon})=><button key={id} className={chosen===id?'active':''} aria-current={chosen===id?'page':undefined} onClick={()=>choose(id)}>
            <Icon size={18}/><span>{label}</span>{chosen===id&&<ChevronRight className="nav-arrow" size={15}/>}
          </button>)}</div>:null
      })}</nav>
      <div className="side-foot"><span className="workspace-dot"/> Synthetic workspace</div>
    </aside>
    <section className="main"><header className="topbar">
      <div className="topbar-start"><button className="mobile-toggle icon-button" onClick={()=>setDrawer(!drawer)} aria-label="Toggle navigation" aria-expanded={drawer} aria-controls="workspace-navigation"><Menu size={20}/></button>
        <div className="crumb"><span>Workspace</span><ChevronRight size={14}/><strong>{active.label}</strong></div></div>
      <div className="topbar-actions">
        <button className="quick-trigger" onClick={launchSearch} aria-label="Search workspace"><Search size={17}/><span>Find a page</span><kbd>Ctrl K</kbd></button>
        <div className="user-chip"><span className="avatar">{session.username.slice(0,1).toUpperCase()}</span><div><strong>{session.username}</strong><small>{labels[session.role]}</small></div></div>
        <button className="icon-button" aria-label="Sign out" title="Sign out" onClick={signout}><LogOut size={18}/></button>
      </div>
    </header>
    <main className="workspace-content" id="workspace-main" tabIndex={-1}>
      <div className="heading"><div><h1>{active.label}</h1>{pageDescriptions[chosen]&&<p>{pageDescriptions[chosen]}</p>}</div>
        {chosen==='overview'&&session.role!=='lab'&&<a className="secondary" href="/api/export"><ArrowDownToLine size={17}/> Export CSV</a>}</div>
      <Notice text={issue||error}/>
      {chosen==='overview'&&<Overview version={revision} role={session.role} pages={navigation.map(item=>item.id)} navigate={choose}/>}
      {chosen==='analytics'&&<Analytics revision={revision}/>}
      {chosen==='models'&&<Models/>}
      {chosen==='appointments'&&<Visits role={session.role} revision={revision} directory={directory} changed={changed}/>}
      {chosen==='telemetry'&&<TelemetryPage revision={revision} directory={directory} changed={changed}/>}
      {chosen==='directory'&&<DirectoryPage directory={directory} changed={changed}/>}
      {chosen==='routes'&&<Routes revision={revision}/>}
      {chosen==='notifications'&&<Notifications revision={revision}/>}
    </main></section>
    <dialog ref={quick} className="quick-dialog" aria-labelledby="quick-title">
      <div className="quick-head"><h2 id="quick-title">Find a page</h2><button className="icon-button" aria-label="Close search" onClick={()=>quick.current?.close()}><X size={18}/></button></div>
      <form onSubmit={event=>{event.preventDefault();if(matches[0])choose(matches[0].id)}}>
        <label><span className="sr-only">Search pages</span><input ref={search} type="search" value={query} onChange={event=>setQuery(event.target.value)} placeholder="Search available pages"/></label>
      </form>
      <div className="quick-results">{matches.length?matches.map(({id,label,icon:Icon})=><button key={id} onClick={()=>choose(id)}><Icon size={18}/>{label}<ArrowRight size={15}/></button>):<p className="empty">No matching pages.</p>}</div>
    </dialog>
  </div>
}
function App(){
  const [session,setSession]=useState<Session|null>()
  useEffect(()=>{api<Session>('session').then(setSession).catch(()=>setSession(null))},[])
  if(session===undefined)return <p>Loading workspace…</p>
  return session?<Workspace session={session} logout={()=>setSession(null)}/>:<Login complete={setSession}/>
}
createRoot(document.getElementById('root')!).render(<App/>)
