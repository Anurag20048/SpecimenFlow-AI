import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { Activity, CalendarDays, FlaskConical, LayoutDashboard, LogOut, Map, Radio, Settings, Bell, ChartNoAxesCombined, BrainCircuit } from 'lucide-react'
import { api } from './api'
import { Analytics, Models } from './insights'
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
  return <main className="login"><section className="welcome"><div className="brand"><Activity/> SpecimenFlow AI</div>
    <h1>Specimen logistics</h1><p>Coordinate mobile appointments, verify custody, and review synthetic laboratory workflows from one workspace.</p>
    <FlaskConical className="decor" size={190} strokeWidth={.5}/></section><section className="login-form"><h2>Sign in</h2><p>Enter your workspace account.</p>
    <Submit label="Sign in" send={async data=>{await api('csrf');await api('login',Object.fromEntries(data));complete(await api('session'))}}>
      <label>Username<input name="username" required autoComplete="username"/></label><label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
    </Submit></section></main>
}
function Board({revision}:{revision:number}) {
  const {data,error}=useData<Record<string,number>>('overview',revision,5000)
  return <><Notice text={error}/><div className="stats">{['appointments','unassigned','in_transit','holds','published'].map(key=>
    <article key={key}><span>{title(key)}</span><strong>{data?.[key]??'—'}</strong></article>)}</div></>
}
const stage=(item:Visit)=>item.hold?'Quality hold':title(item.stage??item.state)
function Visits({role,revision,changed,directory}:{role:string;revision:number;changed:()=>void;directory?:Directory}) {
  const {data,error}=useData<Visit[]>('appointments',revision,5000)
  const [selected,select]=useState('')
  return <><Notice text={error}/><div className="layout">
    <Panel name="Appointment queue">{data?.length?<div className="table"><table><thead><tr><th>Service</th><th>Scheduled</th><th>Status</th><th>Collector</th><th></th></tr></thead><tbody>
      {data.map(item=><tr key={item.id}><td>{item.service}</td><td>{when(item.start)}</td><td><span className={item.hold?'badge hold':'badge'}>{stage(item)}</span></td><td>{item.collector??'—'}</td><td><button onClick={()=>select(item.id)}>Inspect</button></td></tr>)}
    </tbody></table></div>:<p className="empty">{data?'No appointments yet.':'Loading appointments…'}</p>}</Panel>
    {role==='patient'&&<Panel name="Book an appointment"><Submit label="Book appointment" send={async fields=>{
      await api('appointments',{service:Number(fields.get('service')),slot:Number(fields.get('slot')),x:Number(fields.get('x')),y:Number(fields.get('y'))});changed()
    }}><Select name="service" label="Service">{options(directory?.services??[])}</Select><Select name="slot" label="Available slot">{directory?.slots.filter(s=>s.remaining>0).map(s=><option key={s.id} value={s.id}>{when(s.start)} · {s.remaining} free</option>)}</Select>
      <div className="form-grid"><label>Demo grid X<input name="x" type="number" min="0" max="99" required defaultValue="18"/></label><label>Demo grid Y<input name="y" type="number" min="0" max="99" required defaultValue="24"/></label></div></Submit></Panel>}
  </div>{selected&&<VisitDetail key={selected} id={selected} role={role} revision={revision} changed={changed} directory={directory}/>}</>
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
  return <div className="layout"><Panel name="Appointment detail"><Notice text={error}/><p><strong>{item.service}</strong> · {when(item.start)}</p><p>{stage(item)} {item.barcode&&<code>{item.barcode}</code>}</p>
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
function Workspace({session,logout}:{session:Session;logout:()=>void}){
  const navigation=views.filter(item=>item.roles.includes(session.role))
  const [chosen,choose]=useState(navigation[0].id)
  const [revision,update]=useState(0)
  const [issue,setIssue]=useState('')
  const {data:directory,error}=useData<Directory>('directory',revision,10000)
  const changed=()=>update(value=>value+1)
  return <div className="shell"><aside><div className="brand"><Activity/> <span>SpecimenFlow AI</span></div><nav aria-label="Workspace pages">
    {navigation.map(({id,label,icon:Icon})=><button key={id} className={chosen===id?'active':''} onClick={()=>choose(id)}><Icon size={18}/><span>{label}</span></button>)}</nav><small>Synthetic workspace</small></aside>
    <section className="main"><header><span>{labels[session.role]} portal</span><div><strong>{session.username}</strong><button aria-label="Sign out" onClick={()=>api('logout',{}).then(logout).catch(error=>setIssue(display(error)))}><LogOut size={17}/></button></div></header>
    <main><div className="heading"><div><p>{session.organization}</p><h1>{navigation.find(item=>item.id===chosen)?.label}</h1></div>
    {chosen==='overview'&&session.role!=='lab'&&<a className="primary" href="/api/export">Export CSV</a>}</div><Notice text={issue||error}/>
    {chosen==='overview'&&<Board revision={revision}/>}
    {chosen==='analytics'&&<Analytics revision={revision}/>}
    {chosen==='models'&&<Models/>}
    {chosen==='appointments'&&<Visits role={session.role} revision={revision} directory={directory} changed={changed}/>}
    {chosen==='telemetry'&&<TelemetryPage revision={revision} directory={directory} changed={changed}/>}
    {chosen==='directory'&&<DirectoryPage directory={directory} changed={changed}/>}
    {chosen==='routes'&&<Routes revision={revision}/>}
    {chosen==='notifications'&&<Notifications revision={revision}/>}</main></section></div>
}
function App(){
  const [session,setSession]=useState<Session|null>()
  useEffect(()=>{api<Session>('session').then(setSession).catch(()=>setSession(null))},[])
  if(session===undefined)return <p>Loading workspace…</p>
  return session?<Workspace session={session} logout={()=>setSession(null)}/>:<Login complete={setSession}/>
}
createRoot(document.getElementById('root')!).render(<App/>)
