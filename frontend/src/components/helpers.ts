/** Short unique id for list items (crypto.randomUUID needs a secure context, so keep a fallback). */
export function uid(): string {
  return globalThis.crypto?.randomUUID?.() ?? `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`
}

export const ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.md']
export const ACCEPT_ATTR = ACCEPTED_EXTENSIONS.join(',')
export const MAX_UPLOAD_MB = 5 // matches the backend's max_upload_mb

/** A readable error if the file can't be sent, or null when it looks fine. */
export function checkFile(file: File): string | null {
  const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase()
  if (!ACCEPTED_EXTENSIONS.includes(ext)) return 'Please upload a PDF, DOCX or TXT file.'
  if (file.size === 0) return 'The file is empty.'
  if (file.size > MAX_UPLOAD_MB * 1024 * 1024) return `The file is larger than ${MAX_UPLOAD_MB} MB.`
  return null
}

export function stripExtension(name: string): string {
  const dot = name.lastIndexOf('.')
  return dot > 0 ? name.slice(0, dot) : name
}

const NOT_A_NAME = new Set(['cv', 'resume', 'résumé', 'curriculum', 'vitae', 'final', 'updated', 'new', 'latest'])

/** A readable candidate name from a file name: "cv_amaya_fernando.pdf" -> "Amaya Fernando". */
export function displayNameFromFile(filename: string): string {
  const base = stripExtension(filename)
  const words = base
    .split(/[\s_.\-]+/)
    .filter((w) => w && !NOT_A_NAME.has(w.toLowerCase()) && /\p{L}/u.test(w))
    .map((w) => (w === w.toLowerCase() || w === w.toUpperCase() ? w[0].toUpperCase() + w.slice(1).toLowerCase() : w))
  return words.join(' ') || base
}

/** Colour for a 0-100 score: green ≥ 75, amber ≥ 50, red otherwise. */
export function scoreColor(score: number): string {
  if (score >= 75) return 'var(--sb-green)'
  if (score >= 50) return 'var(--sb-amber)'
  return 'var(--sb-red)'
}
