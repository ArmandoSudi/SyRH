import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** A training of a yearly plan; `cout` in USD, null while it is not known (training plan D3). */
export interface LignePlan {
  formation: number
  intitule: string
  agents: number
  cout: string | null
  trimestre: number | null
}

export interface Plan {
  id: number
  annee: number
  numero: number
  statut: StatutOperation
  statut_libelle: string
  /** Why it was rejected, while it waits to be corrected. */
  rejet: string | null
  modifiable: boolean
  budget: string
  lignes: LignePlan[]
}

/** The approved budget of a training against its sessions, in USD (D8, D9). */
export interface LigneSuivi {
  formation: number
  intitule: string
  au_plan: boolean
  trimestre: number | null
  agents_prevus: number
  agents: number
  sessions: number
  sans_cout: number
  budget: string
  realise: string
  engage: string
  reste: string
}

export interface Suivi {
  annee: number
  en_vigueur: Plan | null
  en_preparation: Plan | null
  lignes: LigneSuivi[]
  /** Empty when the year has neither plan nor session. */
  total: Partial<Omit<LigneSuivi, 'formation' | 'intitule' | 'au_plan' | 'trimestre'>>
}

export type Priorite = 'haute' | 'normale'
export type EtatBesoin = 'a_etudier' | 'en_preparation' | 'au_plan' | 'ecarte'

/** A training a service asks for (D1, D2). */
export interface Besoin {
  id: number
  annee: number
  unite: number
  unite_nom: string
  formation: number
  formation_intitule: string
  agents: number
  priorite: Priorite
  priorite_libelle: string
  motif: string
  motif_ecart: string
  etat: EtatBesoin
}

export type BesoinSaisie = Pick<Besoin, 'annee' | 'priorite' | 'motif'> & {
  unite: number | null
  formation: number | null
  agents: number | null
}

export const PRIORITES: { value: Priorite; label: string }[] = [
  { value: 'normale', label: 'Normale' },
  { value: 'haute', label: 'Haute' },
]
export const ETAT_BESOIN: Record<EtatBesoin, { label: string; severity: string }> = {
  a_etudier: { label: 'À étudier', severity: 'warn' },
  en_preparation: { label: 'Au plan en préparation', severity: 'info' },
  au_plan: { label: 'Au plan', severity: 'success' },
  ecarte: { label: 'Écarté', severity: 'secondary' },
}
export const TRIMESTRES = [1, 2, 3, 4].map((n) => ({ value: n, label: `T${n}` }))

const PLANS = '/api/formation/plans/'
const BESOINS = '/api/formation/besoins/'
const poster = <T>(url: string, body: object = {}) => request<T>(url, { method: 'POST', body })

export const fetchSuivi = (annee: number) => request<Suivi>(`${PLANS}?annee=${annee}`)
export const creerPlan = (annee: number) => poster<Suivi>(PLANS, { annee })
export const enregistrerLignes = (id: number, lignes: Omit<LignePlan, 'intitule'>[]) =>
  poster<Suivi>(`${PLANS}${id}/lignes/`, { lignes })
export const ajouterBesoins = (id: number) => poster<Suivi>(`${PLANS}${id}/besoins/`)
export const soumettrePlan = (id: number) => poster<Suivi>(`${PLANS}${id}/soumettre/`)

export const fetchBesoins = (annee: number) => request<Besoin[]>(`${BESOINS}?annee=${annee}`)
export const enregistrerBesoin = (id: number | null, body: BesoinSaisie) =>
  request<Besoin>(id === null ? BESOINS : `${BESOINS}${id}/`, {
    method: id === null ? 'POST' : 'PATCH',
    body,
  })
export const ecarterBesoin = (id: number, motif: string) =>
  poster<Besoin>(`${BESOINS}${id}/ecarter/`, { motif })
export const reprendreBesoin = (id: number) => poster<Besoin>(`${BESOINS}${id}/reprendre/`)
