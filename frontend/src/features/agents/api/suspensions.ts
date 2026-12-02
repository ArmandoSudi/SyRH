import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

export type GenreSuspension = 'disponibilite' | 'detachement'

/** One period of a suspension: a first period or a renewal (suspensions D1, D6). */
export interface PeriodeSuspension {
  id: number
  type_suspension: number
  type_code: string
  type_nom: string
  evenement: GenreSuspension
  /** The type's longest period, null when the decision sets it. */
  duree_max_mois: number | null
  /** The type's renewals allowed, null for no limit. */
  renouvellements_max: number | null
  /** YYYY-MM-DD, first day. */
  date_debut: string
  /** YYYY-MM-DD, planned last day included. */
  date_fin: string
  /** The period it renews, null for a first period. */
  renouvelle: number | null
  reference_decision: string
  date_decision: string | null
  operation: OperationEvenement | null
}

/** The reprise de service that ends a suspension (suspensions D8). */
export interface Reprise {
  id: number
  suspension: number
  type_nom: string
  suspension_debut: string
  date_reprise: string
  reference_decision: string
  date_decision: string | null
  operation: OperationEvenement | null
}

/** A suspension and its renewals, with its reprise and today's state (D9, D19). */
export interface ChaineSuspension {
  id: number
  evenement: GenreSuspension
  type_nom: string
  /** In order, the first period then each renewal. */
  periodes: PeriodeSuspension[]
  reprise: Reprise | null
  /** Validated and the agent suspended today. */
  en_cours: boolean
  /** YYYY-MM-DD: the day after the planned end, while no reprise is validated. */
  reprise_attendue: string | null
}

export interface SuspensionSaisie {
  type_suspension: number | null
  date_debut: string | null
  date_fin: string | null
  renouvelle: number | null
  reference_decision: string
  date_decision: string | null
}

export interface RepriseSaisie {
  suspension: number | null
  date_reprise: string | null
  reference_decision: string
  date_decision: string | null
}

const base = (agentId: number, quoi: string) => `/api/agents/${agentId}/${quoi}/`

/** The agent's suspensions, chain by chain, newest first. */
export function listSuspensions(agentId: number): Promise<ChaineSuspension[]> {
  return request<ChaineSuspension[]>(base(agentId, 'suspensions'))
}

/** Records a suspension or a renewal; opens its operation in draft (D11). */
export function ajouterSuspension(
  agentId: number,
  data: SuspensionSaisie,
): Promise<PeriodeSuspension> {
  return request<PeriodeSuspension>(base(agentId, 'suspensions'), { method: 'POST', body: data })
}

/** Corrects a suspension while it is a draft or rejected (D18). */
export function corrigerSuspension(
  agentId: number,
  id: number,
  data: Partial<SuspensionSaisie>,
): Promise<PeriodeSuspension> {
  return request<PeriodeSuspension>(`${base(agentId, 'suspensions')}${id}/`, {
    method: 'PATCH',
    body: data,
  })
}

/** Records the reprise de service; opens its operation in draft (D11). */
export function ajouterReprise(agentId: number, data: RepriseSaisie): Promise<Reprise> {
  return request<Reprise>(base(agentId, 'reprises'), { method: 'POST', body: data })
}

/** Corrects a reprise while it is a draft or rejected (D18). */
export function corrigerReprise(
  agentId: number,
  id: number,
  data: Partial<RepriseSaisie>,
): Promise<Reprise> {
  return request<Reprise>(`${base(agentId, 'reprises')}${id}/`, { method: 'PATCH', body: data })
}
