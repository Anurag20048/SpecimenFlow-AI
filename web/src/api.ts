export async function api<T>(path:string, data?:Record<string,unknown>):Promise<T> {
  const csrf = document.cookie.split('; ').find(cookie=>cookie.startsWith('csrftoken='))?.split('=')[1] ?? ''
  const response = await fetch('/api/'+path,data ? {method:'POST',headers:{'Content-Type':'application/json',
    'X-CSRFToken':csrf},body:JSON.stringify(data)} : undefined)
  if (response.status === 204) return undefined as T
  const payload = await response.json().catch(()=>null)
  if (!response.ok) throw new Error(payload?.detail ?? (payload ? Object.values(payload).flat().join(' ') : 'Request failed. Confirm the API is running.'))
  return payload as T
}
