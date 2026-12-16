// Export every UI string for native-speaker and clinical review.
// Usage: node scripts/export_review_pack.mjs
import { mkdirSync, writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { dirname, join } from 'node:path'
import { DICTIONARIES, LOCALES } from '../src/i18n/config.js'

const here = dirname(fileURLToPath(import.meta.url))
const target = join(here, '..', '..', 'docs', 'review', 'i18n-strings.csv')
const locales = LOCALES.map((locale) => locale.code)
const keys = [...new Set(Object.values(DICTIONARIES).flatMap((dict) => Object.keys(dict)))].sort()

const cells = (values) =>
  values
    .map((value) => `"${String(value ?? '').replaceAll('"', '""').replaceAll('\n', ' ')}"`)
    .join(',')

const lines = [
  cells(['key', ...locales, 'native_speaker_verdict', 'suggested_wording', 'clinical_signoff', 'reviewer', 'date']),
  ...keys.map((key) =>
    cells([
      key,
      ...locales.map((code) => DICTIONARIES[code]?.[key] ?? ''),
      'pending',
      '',
      'pending',
      '',
      '',
    ]),
  ),
]

mkdirSync(dirname(target), { recursive: true })
writeFileSync(target, `${lines.join('\n')}\n`, 'utf8')
console.log(`Wrote ${keys.length} strings x ${locales.length} locales to ${target}`)
