import type {
  ElementCalcul,
  PretCalcul,
  Rappel,
  RattrapageCNSS,
  TropPercu,
} from '@/features/paie/api/calcul'
import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

// The final settlement of the agents who leave (specs/2026-12-17-final-settlement). Amounts are
// decimal strings in USD, months YYYY-MM, days of leave numbers with halves.

export type EtatDecompte =
  'a_preparer' | 'attente' | 'rejete' | 'a_payer' | 'paye' | 'annule' | 'ancienne'

export interface LigneDecompte {
  rubrique: number
  libelle: string
  nature: string
  montant: string
  motif: string
}

export interface Decompte {
  jours_conge: number
  /** The balance on the last day of service, as read at the entry; null without a history. */
  solde_conge: number | null
  motif_conge: string
  lignes: LigneDecompte[]
  statut: StatutOperation
  statut_libelle: string
  auteur: string | null
  motif_rejet: string | null
  motif_annulation: string
}

/** An exit not settled (`id` and `decompte` null), or a décompte (D16). */
export interface Sortant {
  id: number | null
  agent: number
  matricule: string
  agent_nom: string
  sortie: { date: string; motif: string; deces: boolean }
  /** What is left of their loans. */
  prets_reste: string
  etat: EtatDecompte
  etat_libelle: string
  decompte: Decompte | null
  /** The month that pays it. */
  mois: string | null
  net: string | null
  /** What the agent still owes once paid. */
  reste_du: string | null
  /** The closing that pays it still waits for its validation. */
  provisoire: boolean
}

export interface RubriqueSaisie {
  id: number
  code: string
  libelle: string
  nature: string
}

export interface Decomptes {
  prochain_mois: string
  etats: { code: EtatDecompte; libelle: string }[]
  rubriques: RubriqueSaisie[]
  lignes: Sortant[]
}

/** The pay of the month with the décompte: paid, or estimated (D17). */
export interface PaieDecompte {
  mois: string
  payee: boolean
  jours_service: number
  jours_dus: number
  elements: ElementCalcul[]
  rappels: Rappel[]
  trop_percu: TropPercu | null
  rattrapages: RattrapageCNSS[]
  prets: PretCalcul[]
  decompte: { sortie: string; reste_du: string | null } | null
  /** Null while something is missing, told in `problemes`. */
  net: string | null
  problemes: string[]
}

export interface Estimation {
  proposition: { solde: number | null; deja_payes: number; jours: number }
  paie: PaieDecompte | null
}

export interface AyantDroit {
  lien: string
  id: number
  nom: string
  date_naissance: string
}

export interface ValeursDecompte {
  jours_conge: number | null
  motif_conge: string
  lignes: { rubrique: number | null; montant: number | null; motif: string }[]
}

const BASE = '/api/paie/decomptes/'
type Cree = { id: number }

export function fetchDecomptes(): Promise<Decomptes> {
  return request<Decomptes>(BASE)
}

export function fetchDecompte(
  id: number,
): Promise<{ paie: PaieDecompte | null; ayants_droit: AyantDroit[] }> {
  return request(`${BASE}${id}/`)
}

/** Nothing is saved. Without values, the days proposed (D3). */
export function estimerDecompte(
  agent: number,
  data: Partial<ValeursDecompte> = {},
): Promise<Estimation> {
  return request<Estimation>(`${BASE}estimation/`, { method: 'POST', body: { agent, ...data } })
}

/** Submitted at once to the author's superior (D1). */
export function saisirDecompte(data: ValeursDecompte & { agent: number }): Promise<Cree> {
  return request<Cree>(BASE, { method: 'POST', body: data })
}

export function corrigerDecompte(id: number, data: ValeursDecompte): Promise<Cree> {
  return request<Cree>(`${BASE}${id}/`, { method: 'PATCH', body: data })
}

export function retirerDecompte(id: number): Promise<void> {
  return request<void>(`${BASE}${id}/retirer/`, { method: 'POST' })
}

export function annulerDecompte(id: number, motif: string): Promise<void> {
  return request<void>(`${BASE}${id}/annuler/`, { method: 'POST', body: { motif } })
}
