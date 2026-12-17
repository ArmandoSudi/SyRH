import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

// The loans and the advances, and the entries that wait for their validation
// (specs/2026-12-16-advances-and-loans). Amounts are decimal strings in USD, months YYYY-MM.

export type NaturePret = 'pret' | 'avance'
export type EtatPret =
  'attente' | 'rejete' | 'a_venir' | 'en_cours' | 'suspendu' | 'solde' | 'arrete'
export type GenreChangement = 'suspension' | 'remboursement' | 'arret'

interface Saisie {
  id: number
  motif: string
  statut: StatutOperation
  statut_libelle: string
  auteur: string | null
  motif_rejet: string | null
}

/** What happened to a validated loan (D13): its months, or its amount and its day, or neither. */
export interface ChangementPret extends Saisie {
  genre: GenreChangement
  genre_libelle: string
  premier_mois: string | null
  nombre_mois: number | null
  montant: string | null
  recu_le: string | null
}

export interface Pret extends Saisie {
  agent: number
  matricule: string
  agent_nom: string
  /** Not paid today: gone, suspended or without a contract. */
  hors_service: boolean
  agent_statut: string
  nature: NaturePret
  nature_libelle: string
  montant: string
  premier_mois: string
  nombre_mois: number
  mensualite: string
  etat: EtatPret
  etat_libelle: string
  retenu: string
  rembourse: string
  /** Still to withhold. */
  reste: string
  /** What will not be withheld, once the loan is stopped. */
  abandonne: string | null
  /** The month of the last instalment, when each pay can bear its own. */
  fin_prevue: string | null
  changements: ChangementPret[]
}

export interface AgentPret {
  id: number
  matricule: string
  nom: string
  dernier_net: { net: string; mois: string } | null
}

export interface Prets {
  /** The next pay that can withhold an instalment. */
  prochain_mois: string
  etats: { code: EtatPret; libelle: string }[]
  prets: Pret[]
  agents: AgentPret[]
}

export interface ValeursPret {
  nature: NaturePret
  montant: number | null
  premier_mois: string | null
  nombre_mois: number | null
  motif: string
}

export interface ValeursChangement {
  genre: GenreChangement
  premier_mois?: string | null
  nombre_mois?: number | null
  montant?: number | null
  recu_le?: string | null
  motif: string
}

export interface RetenuePret {
  mois: string
  montant: string
  reste: string
  /** The closing of that month still waits for its validation. */
  provisoire: boolean
}

const BASE = '/api/paie/prets/'
type Cree = { id: number }

export function fetchPrets(): Promise<Prets> {
  return request<Prets>(BASE)
}

export function fetchRetenues(id: number): Promise<{ retenues: RetenuePret[] }> {
  return request<{ retenues: RetenuePret[] }>(`${BASE}${id}/`)
}

/** Submitted at once to the author's superior (D1). */
export function saisirPret(data: ValeursPret & { agent: number | null }): Promise<Cree> {
  return request<Cree>(BASE, { method: 'POST', body: data })
}

export function corrigerPret(id: number, data: ValeursPret): Promise<Cree> {
  return request<Cree>(`${BASE}${id}/`, { method: 'PATCH', body: data })
}

export function retirerPret(id: number): Promise<void> {
  return request<void>(`${BASE}${id}/retirer/`, { method: 'POST' })
}

export function changerPret(id: number, data: ValeursChangement): Promise<Cree> {
  return request<Cree>(`${BASE}${id}/changements/`, { method: 'POST', body: data })
}

export function corrigerChangement(id: number, data: ValeursChangement): Promise<Cree> {
  return request<Cree>(`${BASE}changements/${id}/`, { method: 'PATCH', body: data })
}

export function retirerChangement(id: number): Promise<void> {
  return request<void>(`${BASE}changements/${id}/retirer/`, { method: 'POST' })
}
