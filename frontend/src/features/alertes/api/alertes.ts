import { request } from '@/shared/utils/http'

export type EtatAlerte = 'ouverte' | 'echue' | 'resolue'
export type FiltreEtat = EtatAlerte | 'fermees'

/** A lead time reached for one deadline (alert engine D9). Dates are YYYY-MM-DD. */
export interface Alerte {
  id: number
  type: number
  type_nom: string
  type_code: string
  /** The person it is about: an agent, or an intern (interns D12). */
  agent: { id: number; matricule: string; nom: string } | null
  stagiaire?: { id: number; nom: string } | null
  objet_libelle: string
  echeance: string
  /** Days from today to the due date; negative once past. */
  jours_restants: number
  delai_jours: number
  etat: EtatAlerte
  etat_libelle: string
  ouverte_le: string
  fermee_le: string | null
  /** Not seen yet by the signed-in user (notifications D1). */
  nouvelle: boolean
}

export interface PageAlertes {
  count: number
  next: string | null
  previous: string | null
  results: Alerte[]
}

export interface TypeRecu {
  id: number
  code: string
  nom: string
}

export type EtatExecution = 'en_cours' | 'reussie' | 'echouee' | 'ignoree'

/** The last run of the engine (D15); the error only for administrators. */
export interface Execution {
  id: number
  jour: string
  debut: string
  fin: string | null
  etat: EtatExecution
  etat_libelle: string
  totaux: { ouvertes: number; echues: number; resolues: number }
  avertissements: string[]
  erreur: string | null
}

export interface FiltresAlertes {
  etat: FiltreEtat
  type?: number | null
  page?: number
}

const BASE = '/api/alertes/'

export function fetchAlertes(filtres: FiltresAlertes): Promise<PageAlertes> {
  const search = new URLSearchParams({ etat: filtres.etat })
  if (filtres.type) search.set('type', String(filtres.type))
  if (filtres.page && filtres.page > 1) search.set('page', String(filtres.page))
  return request<PageAlertes>(`${BASE}?${search.toString()}`)
}

/** The user's open alerts not seen yet (notifications D3). */
export function fetchCompte(): Promise<{ nouvelles: number }> {
  return request<{ nouvelles: number }>(`${BASE}compte/`)
}

/** The bell's panel: the ten latest open alerts, unseen first (D5). */
export function fetchRecentes(): Promise<Alerte[]> {
  return request<Alerte[]>(`${BASE}recentes/`)
}

export function marquerVue(id: number): Promise<void> {
  return request(`${BASE}${id}/vue/`, { method: 'POST' })
}

export function toutMarquerVu(): Promise<void> {
  return request(`${BASE}tout-vu/`, { method: 'POST' })
}

export function fetchTypesRecus(): Promise<TypeRecu[]> {
  return request<TypeRecu[]>(`${BASE}types/`)
}

export function fetchDerniereExecution(): Promise<Execution | null> {
  return request<Execution | null>(`${BASE}derniere-execution/`)
}

export const ETATS: { label: string; value: FiltreEtat }[] = [
  { label: 'Ouvertes', value: 'ouverte' },
  { label: 'Échues', value: 'echue' },
  { label: 'Résolues', value: 'resolue' },
  { label: 'Fermées (échues et résolues)', value: 'fermees' },
]

/** The person an alert is about: the link to their page and how to name them. */
export function personne(alerte: Alerte): { to: string; numero: string; nom: string } {
  const { agent, stagiaire } = alerte
  if (agent) return { to: `/agents/${agent.id}`, numero: agent.matricule, nom: agent.nom }
  return { to: `/stagiaires/${stagiaire?.id}`, numero: 'Stagiaire', nom: stagiaire?.nom ?? '' }
}

/** How far off a due date is, in words. */
export function echeanceEnMots(jours: number): string {
  if (jours === 0) return "Aujourd'hui"
  if (jours === 1) return 'Demain'
  if (jours > 0) return `Dans ${jours} jours`
  return jours === -1 ? 'Hier' : `Il y a ${-jours} jours`
}

/** The tag colour of an open alert by the days left. */
export function urgence(jours: number): 'danger' | 'warn' | 'info' {
  if (jours <= 30) return 'danger'
  if (jours <= 90) return 'warn'
  return 'info'
}
