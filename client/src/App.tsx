import { useEffect, useState } from 'react'
import { safeRender, type Lang } from './localization/renderer'
import { getCase, type NextStep } from './api/api_client'

const SAMPLE_CASE = 'c0a8b7d6-5e4f-4321-9abc-def012345678'

export default function App() {
  const [lang, setLang] = useState<Lang>('ml')
  const [online, setOnline] = useState(navigator.onLine)
  const [next, setNext] = useState<NextStep | null>(null)
  const [status, setStatus] = useState('loading...')

  useEffect(() => {
    getCase(SAMPLE_CASE)
      .then(c => { setNext(c.next); setStatus('mock server OK') })
      .catch(() => setStatus('mock server not reachable'))
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => { window.removeEventListener('online', on); window.removeEventListener('offline', off) }
  }, [])

  return (
    <div style={{ padding: 16, fontFamily: "'Noto Sans Malayalam', sans-serif" }}>
      {!online && <div>{safeRender('err.offline.banner', {}, lang)}</div>}
      <button onClick={() => setLang(lang === 'ml' ? 'en' : 'ml')}>
        {safeRender(lang === 'ml' ? 'ui.language.option_en' : 'ui.language.option_ml', {}, lang)}
      </button>
      <h1>{safeRender('ui.language.title', {}, lang)}</h1>
      <p>{status}</p>
      {next?.type === 'question' && (
        <div>
          <p>{safeRender('ui.question.frame', { n: next.question_number, total: 3 }, lang)}</p>
          <h2>{safeRender(next.text.key, next.text.params, lang)}</h2>
          <ul>
            {next.options.map(o => (
              <li key={o.option_id}>{safeRender(o.label.key, o.label.params, lang)}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}