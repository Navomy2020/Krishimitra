import { load } from 'js-yaml'
import raw from './message_keys.yaml?raw'

export type Lang = 'en' | 'ml'
type Entry = { en: string; ml?: string }

const catalog = load(raw) as Record<string, Entry>
export function render(
  key: string,
  params: Record<string, string | number> = {},
  lang: Lang = 'en'
): string {
  const entry = catalog[key]
  if (!entry) return key
  const text = lang === 'ml' && entry.ml ? entry.ml : entry.en
  return text.replace(/\{(\w+)\}/g, (_, name) =>
    params[name] !== undefined ? String(params[name]) : `{${name}}`
  )
}