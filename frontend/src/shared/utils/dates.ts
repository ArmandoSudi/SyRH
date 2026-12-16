/** YYYY-MM-DD in local time (toISOString would shift to UTC). */
export function localDate(date: Date): string {
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${date.getFullYear()}-${month}-${day}`
}

/** An ISO date (YYYY-MM-DD) as dd/mm/yyyy; empty values as a dash. */
export function formatDate(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [year, month, day] = iso.split('-')
  return `${day}/${month}/${year}`
}

/** An ISO date (YYYY-MM-DD) as a local Date at midnight; empty values as null. */
export function parseDate(iso: string | null | undefined): Date | null {
  if (!iso) return null
  const [year, month, day] = iso.split('-').map(Number)
  return new Date(year!, month! - 1, day!)
}

/** « décembre 2026 » for a month YYYY-MM. */
export function nomMois(mois: string): string {
  const [annee, m] = mois.split('-').map(Number) as [number, number]
  return new Date(annee, m - 1, 1).toLocaleDateString('fr-FR', { month: 'long', year: 'numeric' })
}

/** « de décembre 2026 », « d'octobre 2026 ». */
export function deMois(mois: string): string {
  const nom = nomMois(mois)
  return /^[aeiou]/.test(nom) ? `d'${nom}` : `de ${nom}`
}

/** The month YYYY-MM moved by a number of months. */
export function decalerMois(mois: string, pas: number): string {
  const [annee, m] = mois.split('-').map(Number) as [number, number]
  return localDate(new Date(annee, m - 1 + pas, 1)).slice(0, 7)
}

/** « le 07/12/2026 », or « du 07/12/2026 au 09/12/2026 », for two ISO dates. */
export function formatPeriode(du: string, au: string): string {
  return du === au ? `le ${formatDate(du)}` : `du ${formatDate(du)} au ${formatDate(au)}`
}
