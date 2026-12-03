import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** A disciplinary sanction (sanctions and distinctions D4, D15). */
export interface Sanction {
  id: number
  type: number
  type_code: string
  type_nom: string
  /** The type withholds part of the salary: rate and months are given. */
  retenue: boolean
  /** The type runs to an end date (a mise à pied). */
  datee: boolean
  /** YYYY-MM-DD, the date of effect, first day of a mise à pied. */
  date_effet: string
  motif: string
  taux_retenue: number | null
  mois_retenue: number | null
  /** YYYY-MM-DD, the first day without the deduction (D11), null without one. */
  fin_retenue: string | null
  /** YYYY-MM-DD, last day of a mise à pied, included. */
  date_fin: string | null
  reference_decision: string
  date_decision: string | null
  operation: OperationEvenement | null
}

/** A distinction (D5, D15). */
export interface Distinction {
  id: number
  type: number
  type_code: string
  type_nom: string
  /** The type comes with a one-off amount. */
  avec_montant: boolean
  date_effet: string
  motif: string
  /** In Congolese francs. */
  montant: number | null
  reference_decision: string
  date_decision: string | null
  operation: OperationEvenement | null
}

export interface SanctionSaisie {
  type: number | null
  date_effet: string | null
  motif: string
  taux_retenue: number | null
  mois_retenue: number | null
  date_fin: string | null
  reference_decision: string
  date_decision: string | null
}

export interface DistinctionSaisie {
  type: number | null
  date_effet: string | null
  motif: string
  montant: number | null
  reference_decision: string
  date_decision: string | null
}

const base = (agentId: number, quoi: string) => `/api/agents/${agentId}/${quoi}/`

/** The agent's sanctions, newest first; needs agents.view_sanction (D14). */
export function listSanctions(agentId: number): Promise<Sanction[]> {
  return request<Sanction[]>(base(agentId, 'sanctions'))
}

/** Records a sanction; opens its operation in draft (D12). */
export function ajouterSanction(agentId: number, data: SanctionSaisie): Promise<Sanction> {
  return request<Sanction>(base(agentId, 'sanctions'), { method: 'POST', body: data })
}

/** Corrects a sanction while it is a draft or rejected (D13). */
export function corrigerSanction(
  agentId: number,
  id: number,
  data: Partial<SanctionSaisie>,
): Promise<Sanction> {
  return request<Sanction>(`${base(agentId, 'sanctions')}${id}/`, { method: 'PATCH', body: data })
}

/** The agent's distinctions, newest first. */
export function listDistinctions(agentId: number): Promise<Distinction[]> {
  return request<Distinction[]>(base(agentId, 'distinctions'))
}

/** Records a distinction; opens its operation in draft (D12). */
export function ajouterDistinction(agentId: number, data: DistinctionSaisie): Promise<Distinction> {
  return request<Distinction>(base(agentId, 'distinctions'), { method: 'POST', body: data })
}

/** Corrects a distinction while it is a draft or rejected (D13). */
export function corrigerDistinction(
  agentId: number,
  id: number,
  data: Partial<DistinctionSaisie>,
): Promise<Distinction> {
  return request<Distinction>(`${base(agentId, 'distinctions')}${id}/`, {
    method: 'PATCH',
    body: data,
  })
}
