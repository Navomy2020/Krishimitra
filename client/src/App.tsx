import { useEffect, useState } from 'react'
import { render, type Lang } from './localization/renderer'
import { healthz } from './api/api_client'

export default function App() {
  const [lang, setLang] = useState<Lang>('ml')
  const [online, setOnline] = useState(navigator.onLine)
  const [health, setHealth] = useState('checking...')

  useEffect(() => {
    healthz().then(r => setHealth(r.status)).catch(() => setHealth('not reachable'))
    const on = () => setOnline(true)
    const off = () => setOnline(false)
    window.addEventListener('online', on)
    window.addEventListener('offline', off)
    return () => {
      window.removeEventListener('online', on)
      window.removeEventListener('offline', off)
    }
  }, [])

  return (
    <div style={{ padding: 16, fontFamily: "'Noto Sans Malayalam', sans-serif" }}>
      {!online && <div>{render('err.offline.banner', {}, lang)}</div>}
      <button onClick={() => setLang(lang === 'ml' ? 'en' : 'ml')}>
        {render(lang === 'ml' ? 'ui.language.option_en' : 'ui.language.option_ml', {}, lang)}
      </button>
      <h1>{render('ui.language.title', {}, lang)}</h1>
      <p>{render('plan.header', { disease: 'blast' }, lang)}</p>
      <p>Backend: {health}</p>
    </div>
  )
}