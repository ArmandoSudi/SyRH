import type {
  OperationEvenement,
  PieceEvenement,
  PieceExigee,
} from '@/features/agents/api/evenements'
import type { EffetPaie, NatureAbsence } from '@/features/referentiels/api/referentiels'
import { request } from '@/shared/utils/http'

export type StatutAbsence =
  'brouillon' | 'soumise' | 'a_approuver' | 'validee' | 'rejetee' | 'annulee'

/** The statuses in the order the filters list them (absences D12). */
export const STATUTS_ABSENCE: { value: StatutAbsence; label: string }[] = [
  { value: 'brouillon', label: 'Brouillon' },
  { value: 'soumise', label: 'Soumise' },
  { value: 'a_approuver', label: 'À approuver' },
  { value: 'validee', label: 'Validée' },
  { value: 'rejetee', label: 'Rejetée' },
  { value: 'annulee', label: 'Annulée' },
]

/** An agent's absence (absences D1, D2, D12 to D14). */
export interface Absence {
  id: number
  type: number
  type_code: string
  type_nom: string
  effet_paie: EffetPaie
  nature: NatureAbsence
  avec_validation: boolean
  /** The code of the document type the absence must carry, "" when none (D4). */
  piece_exigee: string
  /** YYYY-MM-DD, first and last planned days, both included. */
  date_debut: string
  date_fin: string
  /** YYYY-MM-DD, the actual last day after an early return (D14), else null. */
  date_fin_reelle: string | null
  fin_effective: string
  /** Calendar days, both ends included, to the actual end (D2). */
  duree: number
  motif: string
  statut: StatutAbsence
  statut_libelle: string
  date_annulation: string | null
  motif_annulation: string
  annule_par_nom: string | null
}

/** An absence on the agent's fiche, with its pieces and operation. */
export interface AbsenceFiche extends Absence {
  /** YYYY-MM-DD, on a maternity leave; left out for those who may not read them (maternity
   * and sickness D5, D6). */
  naissance_prevue?: string | null
  naissance?: string | null
  operation: OperationEvenement | null
  complet: boolean
  manquantes: string[]
  pieces: PieceExigee[]
  autres: PieceEvenement[]
  autres_confidentielles: number
}

/** An absence on the « Absences » page (D17). */
export interface AbsenceListe extends Absence {
  agent: number
  matricule: string
  agent_nom: string
  /** The agent's unit on the absence's first day. */
  unite_nom: string | null
}

export interface AbsenceSaisie {
  type: number | null
  date_debut: string | null
  date_fin: string | null
  motif: string
  naissance_prevue: string | null
  naissance: string | null
  /** Ids of the agent's documents to attach (D15); on creation only. */
  documents?: number[]
}

export interface FiltresAbsences {
  q?: string
  agent?: number
  type?: number
  unite?: number
  du?: string
  au?: string
  statut?: StatutAbsence
  page?: number
  taille?: number
}

export interface PageAbsences {
  count: number
  next: string | null
  previous: string | null
  results: AbsenceListe[]
}

const base = (agentId: number) => `/api/agents/${agentId}/absences/`

/** The agent's absences, newest first. */
export function listAbsences(agentId: number): Promise<AbsenceFiche[]> {
  return request<AbsenceFiche[]>(base(agentId))
}

/** Records an absence: a draft in the circuit, or validated at once for a type without
 * validation (D11). */
export function ajouterAbsence(agentId: number, data: AbsenceSaisie): Promise<AbsenceFiche> {
  return request<AbsenceFiche>(base(agentId), { method: 'POST', body: data })
}

/** Corrects an absence while it is a draft or rejected. */
export function corrigerAbsence(
  agentId: number,
  id: number,
  data: AbsenceSaisie,
): Promise<AbsenceFiche> {
  return request<AbsenceFiche>(`${base(agentId)}${id}/`, { method: 'PATCH', body: data })
}

/** Cancels a validated absence with its reason (D13). */
export function annulerAbsence(
  agentId: number,
  id: number,
  motif_annulation: string,
): Promise<AbsenceFiche> {
  return request<AbsenceFiche>(`${base(agentId)}${id}/annulation/`, {
    method: 'POST',
    body: { motif_annulation },
  })
}

/** Shortens a validated absence to its actual last day (D14). */
export function raccourcirAbsence(
  agentId: number,
  id: number,
  date_fin_reelle: string | null,
): Promise<AbsenceFiche> {
  return request<AbsenceFiche>(`${base(agentId)}${id}/raccourci/`, {
    method: 'POST',
    body: { date_fin_reelle },
  })
}

/** Records, corrects or empties the birth date of a validated maternity leave (maternity and
 * sickness D5). */
export function enregistrerNaissance(
  agentId: number,
  id: number,
  naissance: string | null,
): Promise<AbsenceFiche> {
  return request<AbsenceFiche>(`${base(agentId)}${id}/naissance/`, {
    method: 'POST',
    body: { naissance },
  })
}

/** Every absence, filtered and paginated, newest first (D17). */
export function fetchAbsences(filtres: FiltresAbsences = {}): Promise<PageAbsences> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filtres)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const query = params.toString()
  return request<PageAbsences>(`/api/agents/absences/${query ? `?${query}` : ''}`)
}

/** « 1 jour », « 5 jours ». */
export function formatDuree(jours: number): string {
  return jours === 1 ? '1 jour' : `${jours} jours`
}
