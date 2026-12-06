// Stateful mock of the Krishimitra gateway (docs/contracts/openapi.yaml).
// Dependency-free (Node >= 18).  Replaces the Prism mock, which cannot accept
// multipart uploads (/health/diagnose, /health/followup) and has no state.
//
//   npm run mock            -> http://localhost:4010   (PORT=... to change)
//
// Every farmer-facing text is {key, params}; every key used here exists in
// docs/contracts/message_keys.yaml.  See client/README.md for the demo script.
//
// Forcing behaviour (all optional; "Prefer" is what api_client.ts already sends):
//   Prefer: example=<question|retake|escalate|diagnosis|improving|worsening>
//   Prefer: code=<400|404|409|413|422>     force that error on any route
//   Prefer: delay=<ms>                     slow response (also header X-Mock-Delay)
//   POST /__mock/reset                     forget all farmers, fields and cases
import { randomUUID } from 'node:crypto'
import { readFileSync } from 'node:fs'
import http from 'node:http'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const HERE = path.dirname(fileURLToPath(import.meta.url))
const PLAN_SAMPLE = JSON.parse(
  readFileSync(path.join(HERE, '..', '..', 'docs', 'contracts', 'plan_sample_blast.json'), 'utf8'),
)

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const MAX_PHOTO_BYTES = 5 * 1024 * 1024
const MAX_PHOTOS = 3
const SCENARIOS = ['question', 'retake', 'escalate', 'diagnosis', 'improving', 'worsening']

const msg = (key, params = {}) => ({ key, params })

// ---- fixed question script (keys from message_keys.yaml) -------------------
const QUESTIONS = [
  {
    question_id: 'q_lesion_shape',
    text: msg('q.lesion_shape'),
    options: ['spindle', 'oval', 'streak'].map((o) => ({
      option_id: o,
      label: msg(`opt.lesion_shape.${o}`),
      image_hint_url: null,
    })),
  },
  {
    question_id: 'q_spot_centre',
    text: msg('q.spot_centre'),
    options: ['grey_centre', 'dark_uniform'].map((o) => ({
      option_id: o,
      label: msg(`opt.spot_centre.${o}`),
      image_hint_url: null,
    })),
  },
]
const TOP3 = [
  { disease_id: 'blast', prob: 0.62 },
  { disease_id: 'brown_spot', prob: 0.25 },
  { disease_id: 'bacterial_leaf_blight', prob: 0.08 },
]
const DIAGNOSIS = {
  type: 'diagnosis',
  disease_id: 'blast',
  posterior: 0.93,
  confirmed: true,
  name: msg('dx.blast'),
}
const RETAKE = { type: 'retake', reason: msg('gate.blurry'), requested_part: 'leaf' }
const ESCALATION = {
  type: 'escalation',
  reason: msg('esc.reason.low_confidence'),
  kcc_number: '1800-180-1551',
}

// ---- errors ----------------------------------------------------------------
const ERRORS = {
  400: ['BAD_REQUEST', 'err.bad_request', () => ({})],
  404: ['NOT_FOUND', 'err.not_found', (p) => ({ resource: p?.resource ?? 'case' })],
  409: ['CASE_WRONG_STATE', 'err.case_wrong_state', (p) => ({ state: p?.state ?? 'PLAN_ISSUED' })],
  413: ['IMAGE_TOO_LARGE', 'err.image_too_large', () => ({ max_mb: 5 })],
  422: ['VALIDATION_ERROR', 'err.validation', (p) => ({ field: p?.field ?? 'photos' })],
}

class HttpError extends Error {
  constructor(status, params, body) {
    super(`http ${status}`)
    this.status = status
    this.params = params
    this.body = body
  }
}
const fail = (status, params) => new HttpError(status, params)

function errorBody(status, params) {
  const [code, key, mk] = ERRORS[status]
  return { error_code: code, message: msg(key, mk(params)) }
}

// ---- multipart (just enough: text fields, and file sizes) ------------------
function parseMultipart(buf, contentType) {
  const m = /boundary=(?:"([^"]+)"|([^;]+))/i.exec(contentType ?? '')
  if (!m) throw fail(400)
  const delimiter = `--${m[1] ?? m[2]}`
  const parts = buf.toString('latin1').split(delimiter).slice(1, -1)
  const fields = {}
  const files = []
  for (const part of parts) {
    const cut = part.indexOf('\r\n\r\n')
    if (cut < 0) throw fail(400)
    const head = part.slice(0, cut)
    const name = /name="([^"]*)"/i.exec(head)?.[1]
    if (!name) throw fail(400)
    const body = part.slice(cut + 4, part.endsWith('\r\n') ? -2 : undefined)
    const isImage = /content-type:\s*image\//i.test(head)
    if (/filename=/i.test(head) && isImage) files.push({ name, size: Buffer.byteLength(body, 'latin1') })
    else fields[name] = Buffer.from(body, 'latin1').toString('utf8') // text, or a JSON part sent as a Blob
  }
  return { fields, files }
}

function checkPhotos(files, name, { min }) {
  const photos = files.filter((f) => f.name === name)
  if (photos.length < min) throw fail(422, { field: name })
  if (photos.length > MAX_PHOTOS || photos.some((p) => p.size > MAX_PHOTO_BYTES)) throw fail(413)
}

// ---- the server ------------------------------------------------------------
export function createMockServer() {
  let farmers = new Map() // phone -> farmer
  let cases = new Map() // id -> case

  const getCase = (id) => {
    if (!UUID.test(id ?? '')) throw fail(422, { field: 'case_id' })
    const c = cases.get(id)
    if (!c) throw fail(404, { resource: 'case' })
    return c
  }
  const touch = (c, state) => {
    if (state) c.state = state
    c.updated_at = new Date().toISOString()
  }
  const pendingStep = (c) => {
    if (c.state === 'ASKING') return { type: 'question', question_number: c.step + 1, ...QUESTIONS[c.step] }
    if (c.state === 'CONFIRMED') return DIAGNOSIS
    if (c.state === 'RETAKE') return RETAKE
    if (c.state === 'ESCALATED') return ESCALATION
    return null
  }
  const newCase = (fieldId, scenario, step = 0) => {
    const now = new Date().toISOString()
    const c = {
      id: randomUUID(), field_id: fieldId, state: 'ASKING', step, scenario,
      plan: null, created_at: now, updated_at: now,
    }
    if (scenario === 'retake') c.state = 'RETAKE'
    else if (scenario === 'escalate') c.state = 'ESCALATED'
    else if (scenario === 'diagnosis') c.state = 'CONFIRMED'
    cases.set(c.id, c)
    return c
  }

  const needJson = (body, fields) => {
    if (!body || typeof body !== 'object' || Array.isArray(body)) throw fail(400)
    for (const f of fields) if (body[f] === undefined) throw fail(422, { field: f })
  }

  const routes = []
  const route = (method, pattern, handler) => routes.push({ method, re: new RegExp(`^${pattern}$`), handler })

  route('GET', '/healthz', () => [200, { status: 'ok', mock: true }])
  route('POST', '/__mock/reset', () => {
    farmers = new Map()
    cases = new Map()
    return [200, { reset: true }]
  })

  route('POST', '/farmers', ({ json }) => {
    needJson(json, ['phone', 'district'])
    if (typeof json.phone !== 'string' || !/^\+[1-9][0-9]{7,14}$/.test(json.phone)) throw fail(422, { field: 'phone' })
    if (typeof json.district !== 'string' || !json.district) throw fail(422, { field: 'district' })
    const language = json.language ?? 'ml'
    if (!['ml', 'en'].includes(language)) throw fail(422, { field: 'language' })
    if (farmers.has(json.phone)) {
      throw new HttpError(409, null, { error_code: 'PHONE_EXISTS', message: msg('err.phone_exists') })
    }
    const farmer = { id: randomUUID(), phone: json.phone, district: json.district, language, created_at: new Date().toISOString() }
    farmers.set(json.phone, farmer)
    return [201, farmer]
  })

  route('POST', '/fields', ({ json }) => {
    needJson(json, ['farmer_id', 'lat', 'lon', 'area_ha'])
    if (!UUID.test(json.farmer_id)) throw fail(422, { field: 'farmer_id' })
    if (typeof json.lat !== 'number' || json.lat < -90 || json.lat > 90) throw fail(422, { field: 'lat' })
    if (typeof json.lon !== 'number' || json.lon < -180 || json.lon > 180) throw fail(422, { field: 'lon' })
    if (typeof json.area_ha !== 'number' || json.area_ha <= 0) throw fail(422, { field: 'area_ha' })
    const season = json.season ?? null
    if (season !== null && !['virippu', 'mundakan', 'puncha'].includes(season)) throw fail(422, { field: 'season' })
    const sowing = json.sowing_date ?? null
    if (sowing !== null && !/^\d{4}-\d{2}-\d{2}$/.test(sowing)) throw fail(422, { field: 'sowing_date' })
    return [201, {
      id: randomUUID(), farmer_id: json.farmer_id, lat: json.lat, lon: json.lon, area_ha: json.area_ha,
      variety: json.variety ?? null, sowing_date: sowing, season, created_at: new Date().toISOString(),
    }]
  })

  route('POST', '/health/diagnose', ({ multipart, scenario }) => {
    const { fields, files } = multipart
    if (!UUID.test(fields.field_id ?? '')) throw fail(422, { field: 'field_id' })
    checkPhotos(files, 'photos', { min: 1 })
    if (fields.case_id !== undefined) {
      // Retake: the same case is updated, no new case is created.
      const c = getCase(fields.case_id)
      if (c.state !== 'RETAKE' || c.field_id !== fields.field_id) throw fail(409, { state: c.state })
      c.scenario = scenario === 'retake' ? 'retake' : 'question'
      c.state = c.scenario === 'retake' ? 'RETAKE' : 'ASKING'
      c.step = 0
      touch(c)
      return [200, { case_id: c.id, state: c.state, top3: c.state === 'RETAKE' ? [] : TOP3, next: pendingStep(c) }]
    }
    const open = [...cases.values()].find(
      (x) => x.field_id === fields.field_id && ['ASKING', 'CONFIRMED', 'PLAN_ISSUED', 'FOLLOW_UP'].includes(x.state),
    )
    if (open) throw fail(409, { state: open.state })
    const c = newCase(fields.field_id, scenario)
    return [200, { case_id: c.id, state: c.state, top3: c.state === 'RETAKE' ? [] : TOP3, next: pendingStep(c) }]
  })

  route('POST', '/health/answer', ({ json }) => {
    needJson(json, ['case_id', 'question_id', 'option_id'])
    const c = getCase(json.case_id)
    if (c.state !== 'ASKING') throw fail(409, { state: c.state })
    const q = QUESTIONS[c.step]
    if (json.question_id !== q.question_id) throw fail(422, { field: 'question_id' })
    if (!q.options.some((o) => o.option_id === json.option_id)) throw fail(422, { field: 'option_id' })
    if (c.scenario === 'escalate') touch(c, 'ESCALATED')
    else if (c.step + 1 < QUESTIONS.length) { c.step += 1; touch(c) }
    else touch(c, 'CONFIRMED')
    return [200, pendingStep(c)]
  })

  route('POST', '/health/symptoms', ({ json, scenario }) => {
    needJson(json, ['field_id', 'picks'])
    if (!UUID.test(json.field_id)) throw fail(422, { field: 'field_id' })
    if (!Array.isArray(json.picks) || json.picks.length < 1) throw fail(422, { field: 'picks' })
    const answered = new Set(json.picks.map((p) => p?.question_id))
    const next = QUESTIONS.findIndex((q) => !answered.has(q.question_id))
    const c = newCase(json.field_id, scenario === 'retake' ? 'question' : scenario, Math.max(next, 0))
    return [200, { case_id: c.id, state: c.state, next: { ...pendingStep(c), question_number: 1 } }]
  })

  route('POST', '/health/plan/(?<id>[^/]+)', ({ json, params }) => {
    const c = getCase(params.id)
    needJson(json, ['preference', 'days_to_harvest'])
    if (Object.keys(json).some((k) => !['preference', 'days_to_harvest'].includes(k))) throw fail(422, { field: 'plan' })
    if (!['organic', 'chemical', 'any'].includes(json.preference)) throw fail(422, { field: 'preference' })
    const d = json.days_to_harvest
    if (d !== null && !(Number.isInteger(d) && d >= 0)) throw fail(422, { field: 'days_to_harvest' })
    if (c.state !== 'CONFIRMED') throw fail(409, { state: c.state })
    const plan = structuredClone(PLAN_SAMPLE)
    plan.case_id = c.id
    plan.preference = json.preference
    plan.field.days_to_harvest = d
    c.plan = { plan_id: randomUUID(), plan }
    touch(c, 'PLAN_ISSUED')
    return [200, c.plan]
  })

  route('GET', '/health/plan/(?<id>[^/]+)', ({ params }) => {
    const c = getCase(params.id)
    if (!c.plan) throw fail(409, { state: c.state })
    return [200, c.plan]
  })

  route('POST', '/health/followup', ({ multipart, scenario }) => {
    const { fields, files } = multipart
    const c = getCase(fields.case_id)
    if (!['7', '14'].includes(fields.day)) throw fail(422, { field: 'day' })
    checkPhotos(files, 'photo', { min: 0 })
    let a
    try { a = JSON.parse(fields.answers ?? '') } catch { throw fail(422, { field: 'answers' }) }
    const shape = { treatment_applied: 'boolean', new_lesions_on_new_leaves: 'boolean', patch_spreading: 'boolean', pct_hills_affected: 'number' }
    for (const [k, t] of Object.entries(shape)) if (typeof a?.[k] !== t) throw fail(422, { field: k })
    if (Object.keys(a).length !== 4 || !Number.isInteger(a.pct_hills_affected) || a.pct_hills_affected < 0 || a.pct_hills_affected > 100) {
      throw fail(422, { field: 'answers' })
    }
    if (!['PLAN_ISSUED', 'FOLLOW_UP'].includes(c.state)) throw fail(409, { state: c.state })
    let status = 'improving'
    if (!a.treatment_applied) status = 'not_treated'
    else if (a.patch_spreading || a.new_lesions_on_new_leaves) status = 'worsening'
    if (scenario === 'improving' || scenario === 'worsening') status = scenario
    const action = { improving: 'fu.action.continue', worsening: 'fu.action.switch_or_escalate', not_treated: 'fu.action.remind' }[status]
    touch(c, 'FOLLOW_UP')
    return [200, { status, next_action: msg(action) }]
  })

  route('POST', '/health/escalate', ({ json }) => {
    needJson(json, ['case_id'])
    const c = getCase(json.case_id)
    if (c.state === 'CLOSED') throw fail(409, { state: c.state })
    touch(c, 'ESCALATED')
    return [200, {
      escalation_id: randomUUID(),
      kvk_contact: { name: 'KVK Thiruvananthapuram', phone: '+910471-0000000', district: 'Thiruvananthapuram' },
      kcc_number: '1800-180-1551',
    }]
  })

  route('GET', '/health/cases/(?<id>[^/]+)', ({ params }) => {
    const c = getCase(params.id)
    return [200, {
      case_id: c.id, field_id: c.field_id, state: c.state,
      top3: ['RETAKE'].includes(c.state) ? [] : TOP3,
      questions_asked: Math.min(c.state === 'ASKING' ? c.step : QUESTIONS.length, 3),
      diagnosis: ['CONFIRMED', 'PLAN_ISSUED', 'FOLLOW_UP'].includes(c.state) ? 'blast' : null,
      severity_pct: null, next: pendingStep(c), created_at: c.created_at, updated_at: c.updated_at,
    }]
  })

  const readBody = (req) =>
    new Promise((resolve, reject) => {
      const chunks = []
      req.on('data', (d) => chunks.push(d))
      req.on('end', () => resolve(Buffer.concat(chunks)))
      req.on('error', reject)
    })

  const server = http.createServer(async (req, res) => {
    const send = (status, body) => {
      res.writeHead(status, {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': '*',
        'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
      })
      res.end(JSON.stringify(body))
    }
    if (req.method === 'OPTIONS') return send(204, {})
    try {
      const url = new URL(req.url, 'http://mock')
      const prefer = Object.fromEntries(
        String(req.headers.prefer ?? '').split(',').map((s) => s.trim().split('=')).filter((p) => p[0]),
      )
      const delay = Number(req.headers['x-mock-delay'] ?? prefer.delay ?? url.searchParams.get('delay') ?? 0)
      if (delay > 0) await new Promise((r) => setTimeout(r, Math.min(delay, 60000)))
      const forced = Number(prefer.code)
      if (forced) {
        if (!ERRORS[forced]) throw fail(400)
        throw fail(forced)
      }
      const scenario = prefer.example ?? req.headers['x-mock-scenario'] ?? url.searchParams.get('scenario') ?? 'question'
      if (!SCENARIOS.includes(scenario)) throw fail(400)
      const hit = routes.find((r) => r.method === req.method && r.re.test(url.pathname))
      if (!hit) throw fail(404, { resource: 'route' })
      const raw = await readBody(req)
      const ctx = { scenario, params: hit.re.exec(url.pathname).groups ?? {} }
      const type = req.headers['content-type'] ?? ''
      if (type.startsWith('multipart/form-data')) ctx.multipart = parseMultipart(raw, type)
      else if (raw.length) {
        try { ctx.json = JSON.parse(raw.toString('utf8')) } catch { throw fail(400) }
      }
      if (hit.re.source.includes('diagnose') || hit.re.source.includes('followup')) {
        if (!ctx.multipart) throw fail(400)
      }
      const [status, body] = hit.handler(ctx)
      send(status, body)
    } catch (e) {
      if (!(e instanceof HttpError)) {
        console.error(e)
        return send(500, { error_code: 'MOCK_BUG', message: msg('err.network.server_error') })
      }
      send(e.status, e.body ?? errorBody(e.status, e.params))
    }
  })
  return server
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const port = Number(process.env.PORT ?? 4010)
  createMockServer().listen(port, () => console.log(`Krishimitra mock listening on http://localhost:${port}`))
}
