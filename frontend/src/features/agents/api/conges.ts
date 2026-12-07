import type { StatutAbsence } from '@/features/agents/api/absences'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

/** A leave of the year with its working days in that year (annual leave D3, D4). */
export interface CongeAnnee {
  id: number
  type_nom: string
  date_debut: string
  date_fin: string
  fin_effective: string
  statut: StatutAbsence
  jours: number
}

/** One year of an agent's annual leave (D7 to D9, D14). */
export interface AnneeConge {
  annee: number
  /** Days carried in from the previous year, or the opening balance (D8, D10). */
  report: number
  report_initial: boolean
  /** Whole months of service in the year so far, and their days with the bonus share. */
  mois: number
  acquis: number
  /** The whole year's months and entitlement, the seniority bonus included. */
  mois_annee: number
  droit: number
  bonus: number
  /** Working days of leave validated, and awaiting validation. */
  pris: number
  en_attente: number
  /** Carried days not taken by 31 December, as things stand. */
  perdus: number
  solde: number
  conges: CongeAnnee[]
}

/** The agent's opening balance (D10). */
export interface SoldeInitial {
  id: number
  annee: number
  jours: number
  motif: string
  operation: OperationEvenement | null
}

export interface Conges {
  annee: number
  aujourdhui: string
  /** Null before the history starts or without a contract. */
  conge: AnneeConge | null
  premiere_annee: number | null
  solde_initial: SoldeInitial | null
}

/** A leave against the balance on its first day (D11, D12, D15). */
export interface ApercuConge {
  jours: number
  solde: number | null
  solde_apres: number | null
  au_dela: number
}

export interface SoldeInitialSaisie {
  annee: number | null
  jours: number | null
  motif: string
}

/** One year of the agent's leave, this year by default. */
export function fetchConges(agentId: number, annee?: number): Promise<Conges> {
  const query = annee ? `?annee=${annee}` : ''
  return request<Conges>(`/api/agents/${agentId}/conges/${query}`)
}

/** A leave's working days and the balance after it, the leave itself left out once saved. */
export function fetchApercuConge(
  agentId: number,
  debut: string,
  fin: string,
  absence?: number | null,
): Promise<ApercuConge> {
  const params = new URLSearchParams({ debut, fin })
  if (absence) params.set('absence', String(absence))
  return request<ApercuConge>(`/api/agents/${agentId}/conges/apercu/?${params}`)
}

/** Records the opening balance as a draft in the circuit. */
export function enregistrerSoldeInitial(
  agentId: number,
  data: SoldeInitialSaisie,
): Promise<SoldeInitial> {
  return request<SoldeInitial>(`/api/agents/${agentId}/solde-conge/`, {
    method: 'POST',
    body: data,
  })
}

/** Corrects the opening balance while a draft or rejected. */
export function corrigerSoldeInitial(
  agentId: number,
  data: SoldeInitialSaisie,
): Promise<SoldeInitial> {
  return request<SoldeInitial>(`/api/agents/${agentId}/solde-conge/`, {
    method: 'PATCH',
    body: data,
  })
}

/** « 1 jour », « 2,5 jours », « -3 jours ». */
export function formatJours(jours: number): string {
  const texte = jours.toLocaleString('fr-FR', { maximumFractionDigits: 1 })
  return Math.abs(jours) <= 1 ? `${texte} jour` : `${texte} jours`
}

/** A leave on the planning: validated, or awaiting validation (D16). */
export interface CongePlanning {
  id: number
  type_nom: string
  date_debut: string
  fin_effective: string
  statut: 'validee' | 'soumise' | 'a_approuver'
}

export interface LignePlanning {
  id: number
  matricule: string
  nom: string
  unite: string | null
  conges: CongePlanning[]
}

/** A month of annual leave by service (D16). */
export interface Planning {
  /** YYYY-MM, and the month's first and last days. */
  mois: string
  debut: string
  fin: string
  jours_feries: { date: string; nom: string }[]
  agents: LignePlanning[]
}

/** The month's leave of the agents in service in a unit and those below it; this month by default. */
export function fetchPlanning(mois?: string | null, unite?: number | null): Promise<Planning> {
  const params = new URLSearchParams()
  if (mois) params.set('mois', mois)
  if (unite) params.set('unite', String(unite))
  const query = params.toString()
  return request<Planning>(`/api/agents/conges/planning/${query ? `?${query}` : ''}`)
}
