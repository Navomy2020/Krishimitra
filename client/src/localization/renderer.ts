import { load } from 'js-yaml'
import raw from './message_keys.yaml?raw'

export type Lang = 'en' | 'ml'
type Entry = { en: string; ml?: string }
const catalog = load(raw) as Record<string, Entry>

export class MessageError extends Error {}

export function render(
  key: string,
  params: Record<string, string | number> = {},
  lang: Lang = 'en'
): string {
  const entry = catalog[key]
  if (!entry) throw new MessageError(`Unknown message key: ${key}`)
  const text = lang === 'ml' && entry.ml ? entry.ml : entry.en
  return text.replace(/\{(\w+)\}/g, (_, name) => {
    if (params[name] === undefined) throw new MessageError(`Missing parameter {${name}} for key ${key}`)
    return String(params[name])
  })
}

export function safeRender(
  key: string,
  params: Record<string, string | number> = {},
  lang: Lang = 'en'
): string {
  try {
    return render(key, params, lang)
  } catch (e) {
    console.error(e)
    return render('err.network.server_error', {}, lang)
  }
}