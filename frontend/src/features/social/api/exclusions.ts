import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** Somebody without medical cover for a time (exclusions D1, D2). */
export interface Exclusion {
  id: number
  agent: number
  agent_nom: string
  matricule: string
  famille: boolean
  /** Who, or « L'agent et toute sa famille ». */
  personne: string
  date_debut: string
  date_fin: string | null
  motif: string
  statut: StatutOperation
  statut_libelle: string
  rejet: string | null
  /** Validated, and it covers today. */
  en_cours: boolean
  auteur: string | null
}

export interface ExclusionSaisie {
  agent: number | null
  famille: boolean
  conjoint: number | null
  enfant: number | null
  date_debut: string | null
  date_fin: string | null
  motif: string
}

const EXCLUSIONS = '/api/social/exclusions/'

export function fetchExclusions(filtres: {
  q: string
  enCours: boolean
  page: number
}): Promise<{ count: number; results: Exclusion[] }> {
  const params = new URLSearchParams({ page: String(filtres.page) })
  if (filtres.q) params.set('q', filtres.q)
  if (filtres.enCours) params.set('en_cours', 'oui')
  return request(`${EXCLUSIONS}?${params}`)
}

export function saisirExclusion(data: ExclusionSaisie): Promise<Exclusion> {
  return request<Exclusion>(EXCLUSIONS, { method: 'POST', body: data })
}

export function finirExclusion(id: number, fin: string | null): Promise<Exclusion> {
  return request<Exclusion>(`${EXCLUSIONS}${id}/fin/`, { method: 'POST', body: { date_fin: fin } })
}
