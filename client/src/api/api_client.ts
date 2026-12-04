const BASE = '/api'

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    const err = new Error('http_' + res.status) as Error & { status: number }
    err.status = res.status
    throw err
  }
  return res.json()
}

export const healthz = () => api<{ status: string }>('/healthz')