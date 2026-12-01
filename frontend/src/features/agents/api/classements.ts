import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** The classification a row follows (promotions D1): the old grade is read, never stored. */
export interface ClassementPrecedent {
  id: number
  echelon: number
  grade: number
  grade_code: string
  grade_nom: string
  echelon_numero: number
  date_effet: string
}

/** One row of the classification history (promotions D14), newest first. */
export interface ClassementHistorique {
  id: number
  echelon: number
  echelon_numero: number
  grade: number
  grade_code: string
  grade_nom: string
  categorie_code: string
  /** YYYY-MM-DD. */
  date_effet: string
  reference_decision: string
  date_decision: string | null
  precedent: ClassementPrecedent | null
  /** Computed from the previous row; null for the first one (the hiring). */
  genre: 'promotion' | 'avancement' | null
  operation: OperationEvenement | null
}

/** What Gestion de carrière enters for a promotion or an advancement (promotions D2, D4). */
export interface ClassementSaisie {
  echelon: number | null
  /** YYYY-MM-DD. */
  date_effet: string | null
  reference_decision: string
  /** YYYY-MM-DD. */
  date_decision: string | null
}

export const GENRE_LIBELLE: Record<NonNullable<ClassementHistorique['genre']>, string> = {
  promotion: 'Promotion',
  avancement: "Avancement d'échelon",
}

/** The agent's classification history, newest first. */
export function listClassements(agentId: number): Promise<ClassementHistorique[]> {
  return request<ClassementHistorique[]>(`/api/agents/${agentId}/classements/`)
}

/** Records a promotion or an advancement; opens its operation in draft (promotions D8). */
export function ajouterClassement(
  agentId: number,
  data: ClassementSaisie,
): Promise<ClassementHistorique> {
  return request<ClassementHistorique>(`/api/agents/${agentId}/classements/`, {
    method: 'POST',
    body: data,
  })
}

/** Corrects a promotion or an advancement while it is a draft or rejected (promotions D13). */
export function corrigerClassement(
  agentId: number,
  id: number,
  data: Partial<ClassementSaisie>,
): Promise<ClassementHistorique> {
  return request<ClassementHistorique>(`/api/agents/${agentId}/classements/${id}/`, {
    method: 'PATCH',
    body: data,
  })
}
