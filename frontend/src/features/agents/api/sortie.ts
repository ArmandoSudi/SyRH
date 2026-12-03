import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** A dependant on the date of death, an ayant droit (exit D12). */
export interface AyantDroit {
  lien: 'Épouse' | 'Fille' | 'Fils'
  id: number
  nom: string
  date_naissance: string
}

/** An agent's exit (exit D1, D15). */
export interface Sortie {
  id: number
  motif: number
  motif_code: string
  motif_nom: string
  retraite: boolean
  deces: boolean
  /** YYYY-MM-DD: the last day in service, included. */
  date_sortie: string
  reference_decision: string
  date_decision: string | null
  operation: OperationEvenement | null
  /** For a death, the dependants on that day; empty otherwise. */
  ayants_droit: AyantDroit[]
}

export interface SortieSaisie {
  motif: number | null
  date_sortie: string | null
  reference_decision: string
  date_decision: string | null
}

const base = (agentId: number) => `/api/agents/${agentId}/sortie/`

/** The agent's exit, or null. */
export function getSortie(agentId: number): Promise<Sortie | null> {
  return request<Sortie | null>(base(agentId))
}

/** Records the exit; opens its Sortie operation in draft (D13). */
export function enregistrerSortie(agentId: number, data: SortieSaisie): Promise<Sortie> {
  return request<Sortie>(base(agentId), { method: 'POST', body: data })
}

/** Corrects the exit while it is a draft or rejected (D14). */
export function corrigerSortie(
  agentId: number,
  id: number,
  data: Partial<SortieSaisie>,
): Promise<Sortie> {
  return request<Sortie>(`${base(agentId)}${id}/`, { method: 'PATCH', body: data })
}
