import type { EffetPaie, NatureAbsence } from '@/features/referentiels/api/referentiels'
import { request } from '@/shared/utils/http'

/** The agent's sick leave over the 12 months ending today (maternity and sickness D7, D19). */
export interface CumulMaladie {
  cumul: number
  /** YYYY-MM-DD, the first of those 12 months. */
  depuis: string
}

/** A sick leave with the cumul on its last day and the limit, in calendar days (D9, D10). */
export interface ApercuMaladie {
  jours: number
  cumul: number
  limite: number
  /** The limit in words, « six mois ». */
  limite_libelle: string
  au_dela: number
}

export function fetchCumulMaladie(agentId: number): Promise<CumulMaladie> {
  return request<CumulMaladie>(`/api/agents/${agentId}/maladies/`)
}

/** The sick leave itself is left out of the cumul once saved (`absence`). */
export function fetchApercuMaladie(
  agentId: number,
  type: number,
  debut: string,
  fin: string,
  absence?: number | null,
): Promise<ApercuMaladie> {
  const params = new URLSearchParams({ type: String(type), debut, fin })
  if (absence) params.set('absence', String(absence))
  return request<ApercuMaladie>(`/api/agents/${agentId}/maladies/apercu/?${params}`)
}

/** The last day SyRH sets for a maternity leave (D4). */
export async function fetchFinMaternite(
  agentId: number,
  type: number,
  debut: string,
): Promise<string> {
  const params = new URLSearchParams({ type: String(type), debut })
  const { fin } = await request<{ fin: string }>(
    `/api/agents/${agentId}/maternite/apercu/?${params}`,
  )
  return fin
}

/** A sick or maternity leave in a month, for pay (D11). */
export interface AbsencePaie {
  id: number
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string | null
  type_nom: string
  nature: NatureAbsence
  effet_paie: EffetPaie
  effet_paie_libelle: string
  /** YYYY-MM-DD, the whole leave. */
  date_debut: string
  fin_effective: string
  /** YYYY-MM-DD, its first and last days in the month, and their number. */
  du: string
  au: string
  jours: number
}

export interface MoisPaie {
  /** YYYY-MM. */
  mois: string
  debut: string
  fin: string
  absences: AbsencePaie[]
}

/** The month's validated sick and maternity leave, this month by default. */
export function fetchAbsencesPaie(mois?: string | null, unite?: number | null): Promise<MoisPaie> {
  const params = new URLSearchParams()
  if (mois) params.set('mois', mois)
  if (unite) params.set('unite', String(unite))
  const query = params.toString()
  return request<MoisPaie>(`/api/agents/absences/paie/${query ? `?${query}` : ''}`)
}
