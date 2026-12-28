import { request } from '@/shared/utils/http'

export interface Part {
  nom: string
  nombre: number
}
export interface Depart {
  agent: number
  nom: string
  service: string
  date: string
  motif: string
}
export type Repartition = 'service' | 'categorie' | 'grade' | 'sexe' | 'age'
export interface Effectif {
  jour: string
  effectif: number
  /** Detached or on leave of absence. */
  hors_effectif: number
  engagements: number
  sorties: number
  evolution: { mois: string; valeur: number }[]
  repartitions: Record<Repartition, Part[]>
  /** The next twelve months, late ones included. */
  departs: Depart[]
}
export interface Serie {
  mois: { mois: string; valeur: number | null }[]
}
export interface Depenses {
  devises: (Serie & { devise: string; total: number })[]
}

const BASE = '/api/pilotage/'

export const fetchEffectif = () => request<Effectif>(`${BASE}effectif/`)
export const fetchAbsenteisme = () => request<Serie>(`${BASE}absenteisme/`)
export const fetchMasseSalariale = () => request<Serie>(`${BASE}masse-salariale/`)
export const fetchDepenses = () => request<Depenses>(`${BASE}depenses-medicales/`)
