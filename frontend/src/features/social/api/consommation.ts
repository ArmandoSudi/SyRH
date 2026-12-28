import type { Devise } from '@/features/social/api/tarifs'
import { fetchFichier, request, type Fichier } from '@/shared/utils/http'

export type Groupe = 'agent' | 'beneficiaire' | 'prestataire' | 'mois'
export type Montants = Record<Devise, string>

export interface Demande {
  groupe: Groupe
  /** AAAA-MM, the months of the invoices, both included. */
  du: string
  au: string
  prestataire: number | null
  agent: number | null
}

export interface Rang {
  cle: string
  nom: string
  /** The matricule, the relation to the agent, or the provider's code. */
  detail: string
  /** Null without a voucher that says whose care it is, and for a provider or a month. */
  agent: number | null
  bons: number
  actes: number
  montants: Montants
}

export interface Consommation {
  count: number
  results: Rang[]
  totaux: Montants
  /** What the invoices pay below their lines (medical consumption D6). */
  reductions: Montants
}

const CONSOMMATION = '/api/social/consommation/'

function query(params: object): string {
  const lues = Object.entries(params).filter(([, v]) => v !== null)
  return new URLSearchParams(lues.map(([k, v]) => [k, String(v)])).toString()
}

export function fetchConsommation(demande: Demande, page: number): Promise<Consommation> {
  return request<Consommation>(`${CONSOMMATION}?${query({ ...demande, page })}`)
}

export function fetchConsommationExcel(demande: Demande): Promise<Fichier> {
  return fetchFichier(`${CONSOMMATION}excel/?${query(demande)}`)
}
