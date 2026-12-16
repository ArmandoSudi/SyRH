import { request } from '@/shared/utils/http'

/** The kinds of scale, as the API words them (pay scales D2). */
export type GenreBareme = 'par_grade' | 'taux' | 'tranches_ipr' | 'allocations'

export const GENRES_BAREME: Record<GenreBareme, string> = {
  par_grade: 'Montant par grade',
  taux: 'Taux',
  tranches_ipr: 'Tranches de l’IPR',
  allocations: 'Par enfant et pour l’épouse',
}

export interface MontantGrade {
  grade: number
  grade_code: string
  grade_nom: string
  montant: string
}

export interface TrancheIPR {
  /** null for the last bracket, which has no upper bound. */
  plafond: string | null
  taux: string
}

/** A version of an item's values, in force from date_effet (pay scales D1). Decimals come as
 * strings; the values its kind does not use are null or empty. */
export interface Bareme {
  id: number
  rubrique: number
  rubrique_code: string
  date_effet: string
  taux: string | null
  montant_enfant: string | null
  montant_epouse: string | null
  montants: MontantGrade[]
  tranches: TrancheIPR[]
  /** Why it is no longer corrected (payroll run D12); "" when it is. */
  correction_refusee: string
}

/** What a new or corrected version sends: its date and the values of its kind. */
export interface BaremeSaisi {
  rubrique?: number
  date_effet: string | null
  taux?: number | null
  montant_enfant?: number | null
  montant_epouse?: number | null
  montants?: { grade: number; montant: number | null }[]
  tranches?: { plafond: number | null; taux: number | null }[]
}

/** The versions of an item, newest first. */
export function fetchBaremes(rubrique: number): Promise<Bareme[]> {
  return request<Bareme[]>(`/api/paie/baremes/?rubrique=${rubrique}`)
}

export function creerBareme(data: BaremeSaisi): Promise<Bareme> {
  return request<Bareme>('/api/paie/baremes/', { method: 'POST', body: data })
}

export function corrigerBareme(id: number, data: BaremeSaisi): Promise<Bareme> {
  return request<Bareme>(`/api/paie/baremes/${id}/`, { method: 'PATCH', body: data })
}

const nombre = (valeur: string | number) =>
  Number(valeur).toLocaleString('fr-FR', { maximumFractionDigits: 2 })

/** « 1 500 USD », « 5 % ». */
export const usd = (valeur: string | number) => `${nombre(valeur)} USD`
export const pourcent = (valeur: string | number) => `${nombre(valeur)} %`

/** A version in a few words, for the list (pay scales D10). */
export function resume(genre: string, bareme: Bareme): string {
  switch (genre) {
    case 'taux':
      return bareme.taux === null ? '' : pourcent(bareme.taux)
    case 'allocations':
      return `${usd(bareme.montant_enfant ?? 0)} par enfant, ${usd(bareme.montant_epouse ?? 0)} pour l’épouse`
    case 'tranches_ipr':
      return `${bareme.tranches.length} tranche${bareme.tranches.length > 1 ? 's' : ''}`
    case 'par_grade': {
      const montants = bareme.montants.map((m) => Number(m.montant))
      if (!montants.length) return ''
      const [min, max] = [Math.min(...montants), Math.max(...montants)]
      const n = montants.length
      return `${n} grade${n > 1 ? 's' : ''}, de ${usd(min)} à ${usd(max)}`
    }
  }
  return ''
}
