import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** The post a row follows (transfers D1): the old unit and function are read, never stored. */
export interface AffectationPrecedente {
  id: number
  unite: number
  unite_code: string
  unite_nom: string
  fonction: number
  fonction_nom: string
  date_effet: string
}

/** One row of the assignment history (transfers D14), newest first. */
export interface AffectationHistorique {
  id: number
  unite: number
  unite_code: string
  unite_nom: string
  unite_type: string
  fonction: number
  fonction_code: string
  fonction_nom: string
  /** YYYY-MM-DD. */
  date_effet: string
  reference_decision: string
  date_decision: string | null
  precedent: AffectationPrecedente | null
  /** Null for the first row (the hiring). */
  genre: 'mutation' | null
  /** "Mutation", "Changement de fonction" or both (transfers D2). */
  genre_libelle: string | null
  operation: OperationEvenement | null
}

/** What Gestion de carrière enters for a transfer or a function change (transfers D1, D3). */
export interface AffectationSaisie {
  unite: number | null
  fonction: number | null
  /** YYYY-MM-DD. */
  date_effet: string | null
  reference_decision: string
  /** YYYY-MM-DD. */
  date_decision: string | null
}

/** The agent's assignment history, newest first. */
export function listAffectations(agentId: number): Promise<AffectationHistorique[]> {
  return request<AffectationHistorique[]>(`/api/agents/${agentId}/affectations/`)
}

/** Records a transfer or a function change; opens its Mutation operation in draft (D10). */
export function ajouterAffectation(
  agentId: number,
  data: AffectationSaisie,
): Promise<AffectationHistorique> {
  return request<AffectationHistorique>(`/api/agents/${agentId}/affectations/`, {
    method: 'POST',
    body: data,
  })
}

/** Corrects a transfer while it is a draft or rejected (transfers D13). */
export function corrigerAffectation(
  agentId: number,
  id: number,
  data: Partial<AffectationSaisie>,
): Promise<AffectationHistorique> {
  return request<AffectationHistorique>(`/api/agents/${agentId}/affectations/${id}/`, {
    method: 'PATCH',
    body: data,
  })
}
