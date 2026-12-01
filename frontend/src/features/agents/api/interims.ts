import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** An interim: who holds which post, replacing whom, when (interims D1, D9). */
export interface Interim {
  id: number
  agent: number
  agent_matricule: string
  agent_nom: string
  unite: number
  unite_code: string
  unite_nom: string
  unite_type: string
  fonction: number
  fonction_code: string
  fonction_nom: string
  /** The post's holder on the first day, computed; null for a vacant post (D3). */
  titulaire_remplace: number | null
  titulaire_matricule: string | null
  titulaire_nom: string | null
  /** YYYY-MM-DD, first day. */
  date_debut: string
  /** YYYY-MM-DD, last day included. */
  date_fin: string
  reference_decision: string
  date_decision: string | null
}

/** One row of the agent's interims (interims D14): held by the agent ("assure") or in
 * which they are the replaced holder ("remplace"). */
export interface InterimLigne extends Interim {
  role: 'assure' | 'remplace'
  /** Validated and in force today. */
  en_cours: boolean
  operation: OperationEvenement | null
}

/** What Gestion de carrière enters for an interim (interims D1, D5, D7). */
export interface InterimSaisie {
  unite: number | null
  fonction: number | null
  date_debut: string | null
  date_fin: string | null
  reference_decision: string
  date_decision: string | null
}

/** The holder an interim of a post would replace, or why it would be refused. */
export interface ApercuTitulaire {
  titulaire: { id: number; matricule: string; nom: string } | null
  message: string | null
}

const base = (agentId: number) => `/api/agents/${agentId}/interims/`

/** The interims the agent holds or in which they are replaced, newest first. */
export function listInterims(agentId: number): Promise<InterimLigne[]> {
  return request<InterimLigne[]>(base(agentId))
}

/** Records an interim held by the agent; opens its Intérim operation in draft (D8). */
export function ajouterInterim(agentId: number, data: InterimSaisie): Promise<InterimLigne> {
  return request<InterimLigne>(base(agentId), { method: 'POST', body: data })
}

/** Corrects an interim while it is a draft or rejected (D13). */
export function corrigerInterim(
  agentId: number,
  id: number,
  data: Partial<InterimSaisie>,
): Promise<InterimLigne> {
  return request<InterimLigne>(`${base(agentId)}${id}/`, { method: 'PATCH', body: data })
}

/** Who the interim of a post would replace on its first day (D3, D14). */
export function apercuTitulaire(
  agentId: number,
  unite: number,
  fonction: number,
  dateDebut: string,
): Promise<ApercuTitulaire> {
  const query = new URLSearchParams({
    unite: String(unite),
    fonction: String(fonction),
    date_debut: dateDebut,
  })
  return request<ApercuTitulaire>(`${base(agentId)}titulaire/?${query}`)
}
