import { request } from '@/shared/utils/http'

export type MotifRetraite = 'age' | 'carriere'
export type MarqueRetraite = 'retard' | '3' | '6' | '12'

/** An agent's forecast retirement (retirement forecast D1 to D9). Dates are YYYY-MM-DD. */
export interface Retraite {
  /** The last day in service: the day before the anniversary that comes first. */
  date: string
  motif: MotifRetraite
  motif_nom: string
  date_age: string
  /** Null while the career is stopped or unknown. */
  date_carriere: string | null
  marque: MarqueRetraite | null
  carriere_suspendue: boolean
  donnees_incompletes: boolean
  /** A validated exit dated later, when there is one. */
  date_sortie: string | null
}

export interface LigneRetraite {
  id: number
  matricule: string
  nom: string
  unite: string | null
  fonction: string | null
  date_naissance: string
  date_engagement: string | null
  retraite: Retraite
}

/** The forecast (D8, D10): overdue agents first, then one group per year. */
export interface Prevision {
  date: string
  seuils: { age: number; carriere: number }
  horizon: number
  en_retard: LigneRetraite[]
  annees: { annee: number; agents: LigneRetraite[] }[]
}

export interface FiltresRetraite {
  horizon: number
  unite?: number | null
  motif?: MotifRetraite | null
}

export const HORIZON_DEFAUT = 5
export const HORIZON_MAX = 15

const BASE = '/api/agents/retraites/'

function query(filtres: FiltresRetraite): string {
  const search = new URLSearchParams({ horizon: String(filtres.horizon) })
  if (filtres.unite) search.set('unite', String(filtres.unite))
  if (filtres.motif) search.set('motif', filtres.motif)
  return `?${search.toString()}`
}

export function fetchPrevision(filtres: FiltresRetraite): Promise<Prevision> {
  return request<Prevision>(`${BASE}${query(filtres)}`)
}

/** The Excel export of the same forecast (D13), a plain link: the session cookie goes with it. */
export function exportUrl(filtres: FiltresRetraite): string {
  return `${BASE}export/${query(filtres)}`
}

/** The label and tag colour of a mark (D8, D9). */
export const MARQUES: Record<
  MarqueRetraite,
  { label: string; severity: 'danger' | 'warn' | 'info' }
> = {
  retard: { label: 'En retard', severity: 'danger' },
  '3': { label: 'Dans 3 mois', severity: 'danger' },
  '6': { label: 'Dans 6 mois', severity: 'warn' },
  '12': { label: 'Dans 12 mois', severity: 'info' },
}

/** The notes shown beside a forecast (D5, D6, D7). */
export function remarques(retraite: Retraite): string[] {
  const notes: string[] = []
  if (retraite.carriere_suspendue) notes.push('Carrière suspendue')
  if (retraite.donnees_incompletes) notes.push('Données incomplètes')
  return notes
}
