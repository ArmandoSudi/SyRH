import type { RappelDouble } from '@/features/paie/api/calcul'
import type { EtatPeriode } from '@/features/paie/api/periodes'
import { fetchFichier, request, type Fichier } from '@/shared/utils/http'

// The control report: each agent's pay against another month's
// (specs/2026-12-16-control-report). Amounts are decimal strings in USD.

export interface Justification {
  id: number
  motif: string
  auteur: string | null
  le: string
  /** False once the anomaly reads otherwise: it must be written again (D13). */
  valable: boolean
}

export interface CauseEcart {
  code: string
  libelle: string
  /** What SyRH saw: « Grade GA → GB, promotion au 01/12/2026 ». */
  detail: string
  /** The files do not explain it: it stops the closing until it is justified (D9 to D14). */
  anomalie: boolean
  justification: Justification | null
}

export interface EcartRubrique {
  cle: string
  libelle: string
  nature: string
  avant: string
  apres: string
  /** On the net pay: a higher deduction is negative (D4). */
  effet: string
  causes: string[]
}

export type GenreEcart = 'variation' | 'entree' | 'sortie'

export interface EcartAgent {
  genre: GenreEcart
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string
  /** The agent's unit and those above it. */
  unites: number[]
  net_avant: string
  net_apres: string
  ecart: string
  /** Empty for an entry or an exit. */
  rubriques: EcartRubrique[]
  causes: CauseEcart[]
}

export interface TotauxMois {
  agents: number
  total_brut: string
  avantages: string
  total_retenues: string
  net: string
}

export interface Rapport {
  mois: string
  reference: string
  totaux: { avant: TotauxMois; apres: TotauxMois }
  rapprochement: Record<GenreEcart, { agents: number; ecart: string }>
  inchanges: number
  incomplets: { agent: number; matricule: string; agent_nom: string; problemes: string[] }[]
  rappels_double_paie?: RappelDouble[]
  nombre: number
  anomalies: number
  a_justifier: number
  agents: EcartAgent[]
}

export interface Controle {
  mois: string
  etat: EtatPeriode
  /** Whether an anomaly can still be justified. */
  modifiable: boolean
  /** Against the month just before, the report that counts (D2). */
  habituelle: boolean
  /** As submitted with the closing (D15). */
  enregistre: boolean
  /** The months it can be compared with, the latest first. */
  references: string[]
  /** Null when the month has nothing to be compared with. */
  rapport: Rapport | null
}

export interface FiltresControle {
  unite: number | null
  cause: string | null
  minimum: number | null
}

export const ANOMALIES = 'anomalies'
const BASE = '/api/paie/controle/'

export function fetchControle(mois: string, reference?: string | null): Promise<Controle> {
  const params = new URLSearchParams({ mois })
  if (reference) params.set('reference', reference)
  return request<Controle>(`${BASE}?${params}`)
}

export function fetchControleFichier(
  format: 'pdf' | 'excel',
  mois: string,
  reference: string | null,
  filtres: FiltresControle,
): Promise<Fichier> {
  const params = new URLSearchParams({ mois })
  if (reference) params.set('reference', reference)
  for (const [nom, valeur] of Object.entries(filtres)) {
    if (valeur) params.set(nom, String(valeur))
  }
  return fetchFichier(`${BASE}${format}/?${params}`)
}

/** Writes the justification of an anomaly, or corrects it. */
export function justifierEcart(data: {
  mois: string
  agent: number
  cause: string
  motif: string
}): Promise<Justification> {
  return request<Justification>(`${BASE}justifications/`, { method: 'POST', body: data })
}

export function retirerJustification(id: number): Promise<void> {
  return request(`${BASE}justifications/${id}/`, { method: 'DELETE' })
}
