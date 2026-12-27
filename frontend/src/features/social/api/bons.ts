import type { Prestataire } from '@/features/social/api/prestataires'
import type { StatutOperation } from '@/features/validations/api/validations'
import { fetchFichier, request, type Fichier } from '@/shared/utils/http'

export type Lien = 'agent' | 'conjoint' | 'enfant'

export interface TypeSoin {
  id: number
  nom: string
  /** Closed, it stays on the vouchers already issued (care vouchers D11). */
  propose: boolean
}

/** A voucher with the names it was issued with (care vouchers D4). */
export interface Bon {
  id: number
  numero: string
  agent: number
  agent_matricule: string
  agent_nom: string
  conjoint: number | null
  enfant: number | null
  beneficiaire_nom: string
  beneficiaire_naissance: string
  lien: Lien
  lien_libelle: string
  prestataire: number
  prestataire_nom: string
  type_soin: number
  type_soin_nom: string
  date_emission: string
  /** The last day of validity. */
  date_fin: string
  urgence: boolean
  date_soins: string | null
  motif: string
  /** Where an emergency stands in the circuit; null for an ordinary voucher (D26). */
  validation: {
    statut: StatutOperation
    statut_libelle: string
    dernier_motif: string | null
    peut_corriger: boolean
  } | null
  emetteur: string | null
}

export interface Impression {
  /** 1 for the original; the next ones are duplicates (voucher printing D12). */
  rang: number
  le: string
  par: string | null
}

/** One voucher read on its own: with its prints, which the list leaves out (voucher printing D13). */
export interface BonDetail extends Bon {
  impressions: Impression[]
  /** Its last day has passed. */
  expire: boolean
}

export interface FiltresBons {
  q: string
  /** YYYY-MM-DD, on the day of issue. */
  debut: string | null
  fin: string | null
  prestataire: number | null
  type_soin: number | null
  urgence: 'oui' | 'non' | null
  page: number
}

/** The agent or a dependant; `refus` says why they are not covered, or is empty. */
export interface Personne {
  lien: Lien
  lien_libelle: string
  id: number
  nom: string
  naissance: string
  refus: string
}

export interface Couverture {
  refus: string
  personnes: Personne[]
}

export interface Beneficiaire {
  agent: number | null
  conjoint: number | null
  enfant: number | null
  prestataire: number | null
}

export type BonSaisie = Beneficiaire & { type_soin: number | null }
export type UrgenceSaisie = BonSaisie & { date_soins: string | null; motif: string }

const BONS = '/api/social/bons/'
const TYPES = '/api/social/types-soin/'

function query(params: object): string {
  const lues = Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== '')
  return new URLSearchParams(lues.map(([k, v]) => [k, String(v)])).toString()
}

export function fetchBons(filtres: FiltresBons): Promise<{ count: number; results: Bon[] }> {
  return request(`${BONS}?${query(filtres)}`)
}

export function fetchBon(id: number): Promise<BonDetail> {
  return request<BonDetail>(`${BONS}${id}/`)
}

/** Records a print and gives its PDF: never called just to look (voucher printing D11). */
export function imprimerBon(id: number): Promise<Fichier> {
  return fetchFichier(`${BONS}${id}/imprimer/`, new FormData())
}

/** The voucher of a code scanned or typed; the server forgives the case, the spaces and the hyphen. */
export function verifierCode(code: string): Promise<BonDetail> {
  return request<BonDetail>(`${BONS}verifier/`, { method: 'POST', body: { code } })
}

/** Who of an agent's family is covered on a day, today by default (D24, D25). */
export function fetchCouverture(agent: number, jour: string | null): Promise<Couverture> {
  return request<Couverture>(`${BONS}couverture/?${query({ agent, jour })}`)
}

/** The last day of the voucher about to be issued, and why it is early (D13). */
export function fetchValidite(qui: Beneficiaire): Promise<{ fin: string; raison: string }> {
  return request(`${BONS}validite/?${query(qui)}`)
}

export function emettreBon(body: BonSaisie): Promise<Bon> {
  return request<Bon>(BONS, { method: 'POST', body })
}

export function saisirUrgence(body: UrgenceSaisie): Promise<Bon> {
  return request<Bon>(`${BONS}urgence/`, { method: 'POST', body })
}

export function corrigerUrgence(id: number, body: UrgenceSaisie): Promise<Bon> {
  return request<Bon>(`${BONS}${id}/`, { method: 'PATCH', body })
}

export function fetchTypesSoin(): Promise<TypeSoin[]> {
  return request<TypeSoin[]>(TYPES)
}

export function creerTypeSoin(nom: string): Promise<TypeSoin> {
  return request<TypeSoin>(TYPES, { method: 'POST', body: { nom } })
}

export function corrigerTypeSoin(
  id: number,
  body: Partial<Pick<TypeSoin, 'nom' | 'propose'>>,
): Promise<TypeSoin> {
  return request<TypeSoin>(`${TYPES}${id}/`, { method: 'PATCH', body })
}

/** Whether an agreement covers the day, as the server decides it (D8). */
export function sousConvention(prestataire: Prestataire, jour: string): boolean {
  return prestataire.conventions.some(
    (c) => c.date_debut <= jour && (c.date_fin === null || jour <= c.date_fin),
  )
}
