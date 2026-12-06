import { readFileSync } from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { load } from 'js-yaml'
import { afterAll, beforeAll, beforeEach, describe, expect, it } from 'vitest'
import { createMockServer } from './server.mjs'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const CATALOGUE = load(readFileSync(path.join(HERE, '..', '..', 'docs', 'contracts', 'message_keys.yaml'), 'utf8'))
const FIELD = '7b1e2f90-1c3d-4e5f-8a9b-0c1d2e3f4a5b'

let server
let base
const seenKeys = new Set()

beforeAll(async () => {
  server = createMockServer()
  await new Promise((r) => server.listen(0, r))
  base = `http://127.0.0.1:${server.address().port}`
})
afterAll(() => server.close())
beforeEach(() => fetch(`${base}/__mock/reset`, { method: 'POST' }))

function collectKeys(o) {
  if (Array.isArray(o)) o.forEach(collectKeys)
  else if (o && typeof o === 'object') {
    if (typeof o.key === 'string') {
      seenKeys.add(o.key)
      expect(typeof o.params, `params of ${o.key}`).toBe('object')
    }
    Object.values(o).forEach(collectKeys)
  }
}

async function call(method, url, { json, form, prefer } = {}) {
  const headers = {}
  if (json) headers['Content-Type'] = 'application/json'
  if (prefer) headers.Prefer = prefer
  const res = await fetch(base + url, { method, headers, body: json ? JSON.stringify(json) : form })
  const body = await res.json()
  collectKeys(body)
  return { status: res.status, body }
}

const photo = (bytes = 100) => new Blob([new Uint8Array(bytes)], { type: 'image/jpeg' })
function diagnoseForm({ caseId, photos = 1 } = {}) {
  const fd = new FormData()
  fd.append('field_id', FIELD)
  if (caseId) fd.append('case_id', caseId)
  for (let i = 0; i < photos; i++) fd.append('photos', photo(), 'leaf.jpg')
  return fd
}
const diagnose = (opts = {}, prefer) => call('POST', '/health/diagnose', { form: diagnoseForm(opts), prefer })
const answer = (caseId, question_id, option_id, prefer) =>
  call('POST', '/health/answer', { json: { case_id: caseId, question_id, option_id }, prefer })

async function toConfirmed() {
  const d = await diagnose()
  const id = d.body.case_id
  await answer(id, 'q_lesion_shape', 'spindle')
  await answer(id, 'q_spot_centre', 'grey_centre')
  return id
}
const issuePlan = (id) => call('POST', `/health/plan/${id}`, { json: { preference: 'chemical', days_to_harvest: 70 } })

describe('step-by-step flow', () => {
  it('goes q1 -> q2 -> diagnosis -> plan with one case_id', async () => {
    const d = await diagnose()
    expect(d.status).toBe(200)
    expect(d.body.state).toBe('ASKING')
    expect(d.body.next).toMatchObject({ type: 'question', question_id: 'q_lesion_shape', question_number: 1 })
    const id = d.body.case_id

    const a1 = await answer(id, 'q_lesion_shape', 'spindle')
    expect(a1.body).toMatchObject({ type: 'question', question_id: 'q_spot_centre', question_number: 2 })

    const a2 = await answer(id, 'q_spot_centre', 'grey_centre')
    expect(a2.body).toMatchObject({ type: 'diagnosis', disease_id: 'blast', confirmed: true })

    expect((await call('GET', `/health/plan/${id}`)).status).toBe(409) // no plan yet
    const p = await issuePlan(id)
    expect(p.status).toBe(200)
    expect(p.body.plan.case_id).toBe(id)
    const g = await call('GET', `/health/plan/${id}`)
    expect(g.status).toBe(200)
    expect(g.body).toEqual(p.body)

    const c = await call('GET', `/health/cases/${id}`)
    expect(c.body).toMatchObject({ case_id: id, state: 'PLAN_ISSUED', diagnosis: 'blast', next: null })
  })

  it('keeps cases apart', async () => {
    const other = '11111111-1111-4111-8111-111111111111'
    expect((await call('GET', `/health/plan/${other}`)).status).toBe(404)
  })

  it('/health/symptoms starts a case with no CNN output', async () => {
    const r = await call('POST', '/health/symptoms', {
      json: { field_id: FIELD, picks: [{ question_id: 'q_lesion_shape', option_id: 'spindle' }] },
    })
    expect(r.status).toBe(200)
    expect(r.body.next.question_id).toBe('q_spot_centre')
  })
})

describe('unhappy paths', () => {
  it('retake: Prefer example=retake, then the retake keeps the same case', async () => {
    const d = await diagnose({}, 'example=retake')
    expect(d.body).toMatchObject({ state: 'RETAKE', top3: [], next: { type: 'retake', reason: { key: 'gate.blurry' } } })
    const again = await diagnose({ caseId: d.body.case_id })
    expect(again.body.case_id).toBe(d.body.case_id)
    expect(again.body.state).toBe('ASKING')
  })

  it('escalation: Prefer example=escalate, answers then return 409, /escalate works', async () => {
    const d = await diagnose({}, 'example=escalate')
    expect(d.body.state).toBe('ESCALATED')
    expect(d.body.next.type).toBe('escalation')
    const e = await call('POST', '/health/escalate', { json: { case_id: d.body.case_id } })
    expect(e.status).toBe(200)
    expect(e.body.kvk_contact.name).toBeTruthy()
  })

  it('escalation mid-flow: first answer escalates', async () => {
    const d = await diagnose({}, 'example=question')
    const id = d.body.case_id
    await call('POST', '/health/escalate', { json: { case_id: id } })
    expect((await answer(id, 'q_lesion_shape', 'spindle')).status).toBe(409)
  })

  it('409: second open case on a field, and answering a finished case', async () => {
    const id = await toConfirmed()
    expect((await diagnose()).status).toBe(409)
    expect((await answer(id, 'q_spot_centre', 'grey_centre')).status).toBe(409)
    expect((await issuePlan(id)).status).toBe(200)
    expect((await issuePlan(id)).status).toBe(409)
  })

  it('409: duplicate phone', async () => {
    const f = { phone: '+919876543210', district: 'Thiruvananthapuram', language: 'ml' }
    expect((await call('POST', '/farmers', { json: f })).status).toBe(201)
    const dup = await call('POST', '/farmers', { json: f })
    expect(dup.status).toBe(409)
    expect(dup.body.error_code).toBe('PHONE_EXISTS')
  })

  it('422: bad input', async () => {
    expect((await call('POST', '/farmers', { json: { phone: 'bad', district: 'x' } })).status).toBe(422)
    expect((await call('POST', '/fields', { json: { farmer_id: FIELD, lat: 99, lon: 1, area_ha: 1 } })).status).toBe(422)
    const d = await diagnose()
    const id = d.body.case_id
    expect((await answer(id, 'q_lesion_shape', 'nope')).status).toBe(422)
    expect((await answer(id, 'q_spot_centre', 'grey_centre')).status).toBe(422) // not the pending question
    expect((await diagnose({ photos: 0 })).status).toBe(422)
  })

  it('413: more than 3 photos, and a photo over 5 MB', async () => {
    expect((await diagnose({ photos: 4 })).status).toBe(413)
    const fd = new FormData()
    fd.append('field_id', FIELD)
    fd.append('photos', photo(5 * 1024 * 1024 + 1), 'big.jpg')
    expect((await call('POST', '/health/diagnose', { form: fd })).status).toBe(413)
  })

  it('404: unknown case', async () => {
    const r = await call('GET', '/health/cases/11111111-1111-4111-8111-111111111111')
    expect(r.status).toBe(404)
  })

  it('Prefer code=<n> forces that error on any route', async () => {
    for (const code of [400, 404, 409, 413, 422]) {
      const r = await call('GET', '/health/cases/11111111-1111-4111-8111-111111111111', { prefer: `code=${code}` })
      expect(r.status).toBe(code)
      expect(r.body.message.key).toMatch(/^err\./)
    }
  })

  it('slow response: Prefer delay=<ms>', async () => {
    const t = Date.now()
    await call('GET', '/healthz', { prefer: 'delay=300' })
    expect(Date.now() - t).toBeGreaterThanOrEqual(290)
  })
})

describe('registration, follow-up, escalate', () => {
  it('registers a farmer and a field', async () => {
    const f = await call('POST', '/farmers', { json: { phone: '+919876543210', district: 'Thiruvananthapuram' } })
    expect(f.status).toBe(201)
    expect(f.body.language).toBe('ml')
    const fld = await call('POST', '/fields', {
      json: { farmer_id: f.body.id, lat: 8.5, lon: 76.9, area_ha: 0.4, variety: 'Uma', sowing_date: '2026-09-20', season: 'mundakan' },
    })
    expect(fld.status).toBe(201)
    expect(fld.body.season).toBe('mundakan')
  })

  it('follow-up (multipart, with photo) after a plan', async () => {
    const id = await toConfirmed()
    const fd = () => {
      const f = new FormData()
      f.append('case_id', id)
      f.append('day', '7')
      f.append('answers', new Blob([JSON.stringify({ treatment_applied: true, new_lesions_on_new_leaves: false, patch_spreading: false, pct_hills_affected: 10 })], { type: 'application/json' }))
      f.append('photo', photo(), 'leaf.jpg')
      return f
    }
    expect((await call('POST', '/health/followup', { form: fd() })).status).toBe(409) // no plan yet
    await issuePlan(id)
    const ok = await call('POST', '/health/followup', { form: fd() })
    expect(ok.status).toBe(200)
    expect(ok.body).toMatchObject({ status: 'improving', next_action: { key: 'fu.action.continue' } })
    const worse = await call('POST', '/health/followup', { form: fd(), prefer: 'example=worsening' })
    expect(worse.body.status).toBe('worsening')
  })

  it('/healthz', async () => {
    expect((await call('GET', '/healthz')).body.status).toBe('ok')
  })
})

describe('text as keys', () => {
  it('every key the mock returned exists in message_keys.yaml', () => {
    expect(seenKeys.size).toBeGreaterThan(10)
    const missing = [...seenKeys].filter((k) => !(k in CATALOGUE))
    expect(missing).toEqual([])
  })
})
