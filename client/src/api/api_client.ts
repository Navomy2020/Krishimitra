const BASE = '/api'   // Vite proxy -> Prism on :4010 (the /api prefix is removed)

export type Params = Record<string, string | number>
export type MessageRef = { key: string; params?: Params }
export type Option = { option_id: string; label: MessageRef; image_hint_url: string | null }
export type NextStep =
  | { type: 'question'; question_id: string; question_number: number; text: MessageRef; options: Option[] }
  | { type: 'diagnosis'; disease_id: string; posterior: number; confirmed: boolean; name: MessageRef }
  | { type: 'retake'; reason: MessageRef; requested_part: string | null }
  | { type: 'escalation'; reason: MessageRef; kcc_number?: string }
export type DiagnoseResponse = { case_id: string; state: string; top3: { disease_id: string; prob: number }[]; next: NextStep }
export type CaseView = { case_id: string; field_id: string; state: string; next: NextStep | null }

export type ApiError = Error & { status: number; error_code?: string; message_ref?: MessageRef }

async function call<T>(path: string, init: RequestInit = {}, prefer?: string): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (prefer) headers['Prefer'] = prefer          // only used with the Prism mock
  const res = await fetch(BASE + path, { ...init, headers })
  if (!res.ok) {
    let body: { error_code?: string; message?: MessageRef } | null = null
    try { body = await res.json() } catch { /* no body */ }
    const err = new Error('http_' + res.status) as ApiError
    err.status = res.status
    err.error_code = body?.error_code
    err.message_ref = body?.message
    throw err
  }
  return res.json() as Promise<T>
}

const jsonPost = (data: unknown): RequestInit => ({
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(data),
})

export const createFarmer = (d: { phone: string; district: string; language: 'ml' | 'en' }, prefer?: string) =>
  call('/farmers', jsonPost(d), prefer)

export const createField = (
  d: { farmer_id: string; lat: number; lon: number; area_ha: number; variety?: string; sowing_date?: string; season?: string },
  prefer?: string
) => call('/fields', jsonPost(d), prefer)

export function diagnose(fieldId: string, photos: File[], prefer?: string) {
  const fd = new FormData()                       // do NOT set Content-Type; the browser adds the boundary
  fd.append('field_id', fieldId)
  photos.slice(0, 3).forEach(p => fd.append('photos', p))
  return call<DiagnoseResponse>('/health/diagnose', { method: 'POST', body: fd }, prefer)
}

export const answerQuestion = (d: { case_id: string; question_id: string; option_id: string }, prefer?: string) =>
  call<NextStep>('/health/answer', jsonPost(d), prefer)

export const getPlan = (caseId: string, prefer?: string) =>
  call(`/health/plan/${caseId}`, {}, prefer)

export const getCase = (caseId: string, prefer?: string) =>
  call<CaseView>(`/health/cases/${caseId}`, {}, prefer)

export function submitFollowup(caseId: string, day: 7 | 14, answers: object, photo?: File, prefer?: string) {
  const fd = new FormData()
  fd.append('case_id', caseId)
  fd.append('day', String(day))
  fd.append('answers', JSON.stringify(answers))
  if (photo) fd.append('photo', photo)
  return call('/health/followup', { method: 'POST', body: fd }, prefer)
}

export const escalate = (caseId: string, prefer?: string) =>
  call('/health/escalate', jsonPost({ case_id: caseId }), prefer)