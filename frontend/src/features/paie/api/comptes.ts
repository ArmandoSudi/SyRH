import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

// Where each agent is paid, and the accounts that wait for their validation
// (specs/2026-12-16-bank-transfer).

export interface Compte {
  id: number
  banque: number
  banque_code: string
  banque_nom: string
  numero: string
  date_effet: string
}

/** An entry that waits for its validation, or was rejected. */
export interface SaisieCompte extends Compte {
  statut: StatutOperation
  statut_libelle: string
  auteur: string | null
  /** Why it was rejected. */
  motif: string | null
}

export interface AgentCompte {
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string
  /** Gone, but perhaps still to pay. */
  sorti: boolean
  compte: Compte | null
  /** The next validated one, from a later day. */
  a_venir: Compte | null
  saisie: SaisieCompte | null
}

export interface ComptesAgents {
  agents: AgentCompte[]
  banques: { id: number; code: string; nom: string }[]
}

export interface ValeursCompte {
  banque: number | null
  numero: string
  date_effet: string | null
}

const BASE = '/api/paie/comptes/'

export function fetchComptes(): Promise<ComptesAgents> {
  return request<ComptesAgents>(BASE)
}

/** Submitted at once to the author's superior (D1). */
export function saisirCompte(data: ValeursCompte & { agent: number }): Promise<{ id: number }> {
  return request<{ id: number }>(BASE, { method: 'POST', body: data })
}

/** Corrects a rejected entry and submits it again (D4). */
export function corrigerCompte(id: number, data: ValeursCompte): Promise<{ id: number }> {
  return request<{ id: number }>(`${BASE}${id}/`, { method: 'PATCH', body: data })
}

export function retirerCompte(id: number): Promise<void> {
  return request<void>(`${BASE}${id}/retirer/`, { method: 'POST' })
}
