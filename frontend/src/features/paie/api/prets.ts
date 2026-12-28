import type { StatutOperation } from '@/features/validations/api/validations'
import { request, upload } from '@/shared/utils/http'

// The loans and the advances, and the entries that wait for their validation
// (specs/2026-12-16-advances-and-loans), and the banks' loans that the ARPTC withholds
// (specs/2026-12-18-bank-loan-deductions). Amounts are decimal strings in USD, months YYYY-MM.

export type NaturePret = 'pret' | 'avance' | 'pret_bancaire'
export type CausePret = 'changement_banque' | 'deces'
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
  /** A bank's loan only: the bank that lent, why the ARPTC withholds it, its letter's name. */
  banque: number | null
  banque_libelle: string | null
  cause: CausePret | null
  cause_libelle: string | null
  reference: string
  courrier: string | null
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
  /** Their death is validated: only a bank's loan can be entered for them. */
  decede: boolean
}

export interface Prets {
  /** The next pay that can withhold an instalment. */
  prochain_mois: string
  etats: { code: EtatPret; libelle: string }[]
  prets: Pret[]
  agents: AgentPret[]
  /** The banks open today, that can have lent. */
  banques: { id: number; libelle: string }[]
  causes: { code: CausePret; libelle: string }[]
}

export interface ValeursPret {
  nature: NaturePret
  montant: number | null
  premier_mois: string | null
  nombre_mois: number | null
  motif: string
  banque?: number | null
  cause?: CausePret | null
  reference?: string
  /** The bank's letter; a corrected loan keeps its own when none is sent. */
  courrier?: File | null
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

/** A bank's loan goes as a form, with its letter. */
function formulaire(data: ValeursPret & { agent?: number | null }): FormData {
  const form = new FormData()
  for (const [cle, valeur] of Object.entries(data)) {
    if (valeur instanceof File) form.append(cle, valeur, valeur.name)
    else form.append(cle, valeur === null || valeur === undefined ? '' : String(valeur))
  }
  return form
}

/** Submitted at once to the author's superior (D1). */
export function saisirPret(data: ValeursPret & { agent: number | null }): Promise<Cree> {
  if (data.nature === 'pret_bancaire') return upload<Cree>(BASE, formulaire(data))
  return request<Cree>(BASE, { method: 'POST', body: data })
}

export function corrigerPret(id: number, data: ValeursPret): Promise<Cree> {
  if (data.nature === 'pret_bancaire')
    return upload<Cree>(`${BASE}${id}/`, formulaire(data), undefined, 'PATCH')
  return request<Cree>(`${BASE}${id}/`, { method: 'PATCH', body: data })
}

/** Where the bank's letter is served, inline or to download (D3). */
export function courrierUrl(id: number, telechargement = false): string {
  return `${BASE}${id}/courrier/${telechargement ? '?telechargement=1' : ''}`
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
