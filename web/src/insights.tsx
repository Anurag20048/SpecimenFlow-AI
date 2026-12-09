import {useEffect, useState} from 'react'
import type {FormEvent} from 'react'
import {api} from './api'

type Summary = {
  start:string;end:string;
  counts:Record<string,number>;
  rates:{completion:number|null;rejection:number|null};
  timing:{transport_minutes:number|null;lab_turnaround_minutes:number|null};
  trend:{date:string;total:number;collected:number}[];
  services:{service__name:string;total:number;collected:number}[];
  workforce:{collector__user__username:string;assigned:number;collected:number}[];
}

const formatRate = (value:number|null) => value === null ? '—' : new Intl.NumberFormat('en',{style:'percent',maximumFractionDigits:1}).format(value)
const text = (error:unknown)=>error instanceof Error?error.message:String(error)
const metrics = [
  ['booked','Appointments'],['collected','Collected visits'],['cancelled','Cancelled appointments'],
  ['received','Received specimens'],['in_transit','In transit'],['holds','Active quality holds'],
  ['accepted','Accepted specimens'],['rejected','Rejected specimens'],['excursions','Simulated excursions'],
  ['published','Published reports'],['available_collectors','Available phlebotomists'],
]

export function Analytics({revision}:{revision:number}) {
  const [start,setStart]=useState('')
  const [end,setEnd]=useState('')
  const [range,setRange]=useState('')
  const [data,setData]=useState<Summary>()
  const [error,setError]=useState('')
  const [pending,setPending]=useState(true)
  useEffect(()=>{
    let current=true
    setPending(true);setData(undefined);setError('')
    api<Summary>('analytics'+range).then(value=>{if(current)setData(value)})
      .catch(error=>{if(current)setError(text(error))}).finally(()=>{if(current)setPending(false)})
    return ()=>{current=false}
  },[range,revision])
  function filter(event:FormEvent) {
    event.preventDefault()
    const appliedStart=start||data?.start||""
    const appliedEnd=end||data?.end||""
    setStart(appliedStart);setEnd(appliedEnd)
    setRange('?'+new URLSearchParams({start:appliedStart,end:appliedEnd}).toString())
  }
  const max = Math.max(1,...(data?.trend.map(day=>day.total)??[]))
  return <>
    <section className="panel">
      <h2>Scheduled appointment dates</h2>
      <form className="analytics-filter" onSubmit={filter}>
        <label>From (UTC)<input type="date" required value={start||data?.start||''}
          onChange={event=>setStart(event.target.value)}/></label>
        <label>Through (UTC)<input type="date" required value={end||data?.end||''}
          onChange={event=>setEnd(event.target.value)}/></label>
        <button className="primary" type="submit" disabled={pending}>Apply dates</button>
      </form>
      {error&&<p className="error" role="alert">{error}</p>}{pending&&<p role="status">Loading analytics…</p>}
      {data&&<p className="empty">{data.start} to {data.end} · current status of visits scheduled in this period</p>}
    </section>
    {data&&<>
      <div className="stats analytics-stats">{metrics.map(([key,label])=><article key={key}><span>{label}</span>
        <strong>{data.counts[key]}</strong></article>)}
        <article><span>Appointment completion</span><strong>{formatRate(data.rates.completion)}</strong></article>
        <article><span>Specimen rejection</span><strong>{formatRate(data.rates.rejection)}</strong></article>
        <article><span>Mean transport</span><strong>{data.timing.transport_minutes===null?'—':data.timing.transport_minutes+' min'}</strong></article>
        <article><span>Mean lab turnaround</span><strong>{data.timing.lab_turnaround_minutes===null?'—':data.timing.lab_turnaround_minutes+' min'}</strong></article>
      </div>
      <section className="panel"><h2>Scheduled volume by day</h2>
        {data.trend.length===0?<p className="empty">No appointments in this period.</p>:
          <div className="analytics-bars">{data.trend.map(day=><div key={day.date}>
            <span>{day.date}</span><div className="bar-track"><span style={{width:`${day.total/max*100}%`}} /></div>
            <span>{day.total} booked · {day.collected} collected</span>
          </div>)}</div>}
      </section>
      <div className="layout">
        <section className="panel"><h2>Service demand</h2><div className="table"><table><thead><tr><th>Service</th><th>Appointments</th><th>Collected</th></tr></thead>
          <tbody>{data.services.map(row=><tr key={row.service__name}><td>{row.service__name}</td><td>{row.total}</td><td>{row.collected}</td></tr>)}</tbody>
        </table></div>{!data.services.length&&<p className="empty">No service activity.</p>}</section>
        <section className="panel"><h2>Collector workload</h2><div className="table"><table><thead><tr><th>Collector</th><th>Assigned</th><th>Collected</th></tr></thead>
          <tbody>{data.workforce.map(row=><tr key={row.collector__user__username}><td>{row.collector__user__username}</td>
            <td>{row.assigned}</td><td>{row.collected}</td></tr>)}</tbody>
        </table></div>{!data.workforce.length&&<p className="empty">No collector assignments.</p>}</section>
      </div>
    </>}
  </>
}

type Field = {key:string;label:string;min:number;max:number;initial:number;step?:string}
const forecast:Field[]=[
  {key:'weekday',label:'Weekday (0 Monday, 6 Sunday)',min:0,max:6,initial:0},
  {key:'zone',label:'Synthetic zone',min:0,max:2,initial:0},
]
const delay:Field[]=[
  {key:'distance',label:'Synthetic grid distance',min:0,max:22,initial:8,step:'any'},
  {key:'active_bookings',label:'Active bookings',min:1,max:11,initial:4},
  {key:'hour',label:'Hour of day',min:8,max:17,initial:10},
]
const anomaly:Field[]=[
  {key:'value',label:'Simulated sensor value',min:-100,max:150,initial:80,step:'any'},
  {key:'humidity',label:'Simulated humidity',min:0,max:100,initial:42,step:'any'},
]
type Prediction = {model:string;prediction:Record<string,number|boolean>}
function PredictionCard({kind,name,fields,resultKey,unit}:{kind:string;name:string;fields:Field[];resultKey:string;unit:string}) {
  const [result,setResult]=useState<Prediction>()
  const [pending,setPending]=useState(false)
  const [error,setError]=useState('')
  async function run(event:FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form=new FormData(event.currentTarget)
    setResult(undefined);setError('');setPending(true)
    try{setResult(await api<Prediction>('analytics/predict/'+kind,Object.fromEntries(
      fields.map(field=>[field.key,Number(form.get(field.key))])
    )))}
    catch(error){setError(text(error))}
    finally{setPending(false)}
  }
  return <section className="panel"><h2>{name}</h2><form onSubmit={run}>
    {fields.map(field=><label key={field.key}>{field.label}<input type="number" required name={field.key}
      min={field.min} max={field.max} defaultValue={field.initial} step={field.step??'1'}/></label>)}
    <button className="primary" disabled={pending}>{pending?'Running…':'Run '+name.toLowerCase()}</button>
  </form>{error&&<p className="error" role="alert">{error}</p>}
  {result&&<div className="result prediction" role="status">
    <strong>{result.prediction[resultKey]} {unit}</strong>
    {kind==='anomaly'&&<p>{result.prediction.anomaly?'Unusual simulated reading':'Typical simulated reading'}</p>}
    <small>{result.model}</small>
  </div>}</section>
}
export function Models() {
  return <><p className="model-context">Explore predictions for simulated operating conditions. Quality decisions use the separate review workflow.</p>
    <div className="model-grid">
      <PredictionCard kind="forecast" name="Demand forecast" fields={forecast} resultKey="estimated_appointments" unit="appointments" />
      <PredictionCard kind="delay" name="Delay estimate" fields={delay} resultKey="estimated_delay_minutes" unit="minutes" />
      <PredictionCard kind="anomaly" name="Sensor anomaly score" fields={anomaly} resultKey="score" unit="score" />
    </div>
  </>
}
