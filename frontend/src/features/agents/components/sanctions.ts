import { formatDate } from '@/shared/utils/dates'

/** "250 000 FC": an amount in Congolese francs. */
export function formatFrancs(montant: number): string {
  // fr-FR groups with a narrow no-break space, which the app's font does not draw.
  return `${montant.toLocaleString('fr-FR').replace(/\u202f/g, '\u00a0')}\u00a0FC`
}

/** What a sanction does beyond its name (sanctions and distinctions D4, D10, D11):
 * "du 10/03/2025 au 24/03/2025 · retenue de 100 % pendant 1 mois", or "". */
export function effetSanction(s: {
  date_effet?: string
  date_fin?: string | null
  taux_retenue?: number | null
  mois_retenue?: number | null
}): string {
  const parts: string[] = []
  if (s.date_fin) parts.push(`du ${formatDate(s.date_effet)} au ${formatDate(s.date_fin)}`)
  if (s.taux_retenue && s.mois_retenue) {
    parts.push(`retenue de ${s.taux_retenue} % pendant ${s.mois_retenue} mois`)
  }
  return parts.join(' · ')
}
