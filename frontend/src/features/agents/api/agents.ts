import type { Retraite } from '@/features/agents/api/retraites'
import type { Interim } from '@/features/agents/api/interims'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import { request } from '@/shared/utils/http'

export type StatutAgent =
  | 'actif'
  | 'a_venir'
  | 'inactif'
  | 'en_validation'
  | 'sans_contrat'
  | 'detache'
  | 'en_disponibilite'
  | 'sorti'

/** The assignment in force at the list's date (position history D20). */
export interface AffectationActuelle {
  id: number
  unite: number
  unite_code: string
  unite_nom: string
  fonction: number
  fonction_code: string
  fonction_nom: string
  date_effet: string
}

/** The classification in force at the list's date. */
export interface ClassementActuel {
  id: number
  echelon: number
  echelon_numero: number
  grade: number
  grade_code: string
  grade_nom: string
  date_effet: string
}

/** An agent as the list and the pickers show them (agent identity D19, agent list D9). */
export interface AgentResume {
  id: number
  matricule: string
  nom: string
  postnom: string
  prenom: string
  statut?: StatutAgent
  statut_libelle?: string
  affectation_actuelle?: AffectationActuelle | null
  classement_actuel?: ClassementActuel | null
}

export interface Page<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

/** The search parameters of /api/agents/ (agent list D4). */
export interface RechercheAgents {
  q?: string
  unite?: number | null
  grade?: number | null
  fonction?: number | null
  statut?: StatutAgent[]
  /** YYYY-MM-DD; today when absent. */
  date?: string | null
  tri?: 'nom' | 'matricule'
  page?: number
  taille?: number
}

export function rechercheQuery(params: RechercheAgents): string {
  const search = new URLSearchParams()
  if (params.q?.trim()) search.set('q', params.q.trim())
  for (const key of ['unite', 'grade', 'fonction'] as const) {
    const value = params[key]
    if (value) search.set(key, String(value))
  }
  if (params.statut?.length) search.set('statut', params.statut.join(','))
  if (params.date) search.set('date', params.date)
  if (params.tri && params.tri !== 'nom') search.set('tri', params.tri)
  if (params.page && params.page > 1) search.set('page', String(params.page))
  if (params.taille) search.set('taille', String(params.taille))
  const text = search.toString()
  return text ? `?${text}` : ''
}

/** One page of agents matching the search, sorted (agent list D4 to D9). */
export function searchAgents(params: RechercheAgents = {}): Promise<Page<AgentResume>> {
  return request<Page<AgentResume>>(`/api/agents/${rechercheQuery(params)}`)
}

/** One agent by id. */
export function fetchAgent(id: number): Promise<AgentResume> {
  return request<AgentResume>(`/api/agents/${id}/`)
}

/** A contract as the agent's file shows it (contract D19, agent summary page D7). */
export interface ContratResume {
  id: number
  type_contrat: number
  type_code: string
  type_nom: string
  date_debut: string
  /** The last day printed on the contract; null for an open-ended one. */
  date_fin: string | null
  fin_periode_essai: string | null
}

/** Years, months and days of seniority (agent summary page D3). */
export interface Anciennete {
  annees: number
  mois: number
  jours: number
  /** Days of suspensions that do not count, taken out (seniority D5). */
  jours_non_comptes: number
  /** YYYY-MM-DD: the hiring date moved forward by those days. */
  date_reference: string
  /** YYYY-MM-DD: the next anniversary (annuité), null while stopped or after the last contract. */
  prochaine_annuite: string | null
  /** A suspension that does not count is in progress (seniority D7). */
  suspendue: boolean
}

/** An agent's contact details (contact details D2). */
export interface Coordonnees {
  id: number
  adresse: string
  commune: string
  ville: string
  telephone: string
  telephone_secondaire: string
  courriel: string
  urgence_nom: string
  urgence_lien: string
  urgence_telephone: string
}

/** One agent with their whole file, on today (agent summary page D4). */
export interface AgentDetail extends AgentResume {
  sexe: 'M' | 'F'
  sexe_libelle: string
  date_naissance: string
  lieu_naissance: string
  nationalite: string
  statut: StatutAgent
  statut_libelle: string
  affectation_actuelle: AffectationActuelle | null
  classement_actuel: (ClassementActuel & { categorie_code: string }) | null
  /** Absent unless the user reads contact details, the Direction RH only (Q35). */
  coordonnees?: Coordonnees | null
  date_engagement: string | null
  age: number
  anciennete: Anciennete | null
  contrat_actuel: ContratResume | null
  /** The interim the agent holds today, validated (interims D15). */
  interim_actuel: Interim | null
  /** YYYY-MM-DD: the day after the planned end of a suspension without reprise (D9). */
  reprise_attendue: string | null
  /** YYYY-MM-DD: the last day in service once the agent is out (exit D8). */
  date_sortie: string | null
  /** The forecast retirement; null once out of service (retirement forecast D12). */
  retraite_prevue: Retraite | null
  /** The hiring's operation while it is not validated (validation workflow D19). */
  engagement: OperationEvenement | null
  /** The agent's wives by marriage date, whatever their status (end of dependant status D12). */
  conjoints: Conjoint[]
  /** The agent's children, oldest first, whatever their status (children D12). */
  enfants: Enfant[]
}

/** The fields of a wife a user enters (wife D1). */
export interface ConjointSaisie {
  nom: string
  postnom: string
  prenom: string
  /** YYYY-MM-DD. */
  date_naissance: string | null
  lieu_naissance: string
  /** YYYY-MM-DD. */
  date_mariage: string | null
}

/** An agent's wife with her operation (wife D10). */
export interface Conjoint extends ConjointSaisie {
  id: number
  operation: OperationEvenement | null
  /** The end of her dependant status, whatever its status, or null. */
  fin: FinDependance | null
}

export type MotifFin = 'deces' | 'divorce' | 'mariage_enfant'

/** The end of a dependant's status with its operation (end of dependant status D12). */
export interface FinDependance {
  id: number
  motif: MotifFin
  motif_libelle: string
  /** YYYY-MM-DD. */
  date_fin: string
  operation: OperationEvenement | null
}

/** What a user enters to end a dependant's status: the wife or the child, never both. */
export interface FinDependanceSaisie {
  conjoint?: number | null
  enfant?: number | null
  motif: MotifFin | ''
  /** YYYY-MM-DD. */
  date_fin: string | null
}

/** Records the end of a dependant's status; opens its operation in draft (D6). */
export function ajouterFin(agentId: number, data: FinDependanceSaisie): Promise<FinDependance> {
  return request<FinDependance>(`/api/agents/${agentId}/fins-dependance/`, {
    method: 'POST',
    body: data,
  })
}

/** Corrects the end while it is a draft or rejected (D12). */
export function corrigerFin(
  agentId: number,
  id: number,
  data: Partial<FinDependanceSaisie>,
): Promise<FinDependance> {
  return request<FinDependance>(`/api/agents/${agentId}/fins-dependance/${id}/`, {
    method: 'PATCH',
    body: data,
  })
}

/** A child who reaches the age limit soon (end of dependant status D14). */
export interface EcheanceEnfant {
  id: number
  nom: string
  postnom: string
  prenom: string
  sexe: 'M' | 'F'
  date_naissance: string
  date_limite: string
  jours_restants: number
  agent: { id: number; matricule: string; nom: string }
}

/** The children in force who reach the age limit within `jours` days, soonest first. */
export function fetchEcheancesEnfants(jours = 90): Promise<EcheanceEnfant[]> {
  return request<EcheanceEnfant[]>(`/api/agents/echeances-enfants/?jours=${jours}`)
}

/** Adds the agent's wife; opens her Mariage operation in draft (wife D7). */
export function ajouterConjoint(agentId: number, data: ConjointSaisie): Promise<Conjoint> {
  return request<Conjoint>(`/api/agents/${agentId}/conjoint/`, { method: 'POST', body: data })
}

/** Corrects the wife while she is a draft or rejected (wife D10). */
export function corrigerConjoint(
  agentId: number,
  id: number,
  data: Partial<ConjointSaisie>,
): Promise<Conjoint> {
  return request<Conjoint>(`/api/agents/${agentId}/conjoint/${id}/`, {
    method: 'PATCH',
    body: data,
  })
}

/** The fields of a child a user enters (children D1). */
export interface EnfantSaisie {
  nom: string
  postnom: string
  prenom: string
  sexe: 'M' | 'F' | ''
  /** YYYY-MM-DD. */
  date_naissance: string | null
  lieu_naissance: string
}

/** An agent's child with its age and operation (children D12). */
export interface Enfant extends EnfantSaisie {
  id: number
  sexe: 'M' | 'F'
  date_naissance: string
  /** Completed years today. */
  age: number
  /** The day it reaches the age limit, or null without a limit (D9). */
  date_limite: string | null
  operation: OperationEvenement | null
  fin: FinDependance | null
}

/** Adds a child; opens its Naissance operation in draft (children D8). */
export function ajouterEnfant(agentId: number, data: EnfantSaisie): Promise<Enfant> {
  return request<Enfant>(`/api/agents/${agentId}/enfants/`, { method: 'POST', body: data })
}

/** Corrects a child while it is a draft or rejected (children D12). */
export function corrigerEnfant(
  agentId: number,
  id: number,
  data: Partial<EnfantSaisie>,
): Promise<Enfant> {
  return request<Enfant>(`/api/agents/${agentId}/enfants/${id}/`, { method: 'PATCH', body: data })
}

/** One agent with their whole file (agent summary page). */
export function fetchAgentDetail(id: number): Promise<AgentDetail> {
  return request<AgentDetail>(`/api/agents/${id}/`)
}

/** A bank account (bank account D18). */
export interface CompteBancaire {
  id: number
  banque: number
  banque_code: string
  banque_nom: string
  numero: string
  date_effet: string
}

/** The agent's bank accounts and the one pay goes to today; pay profiles only (D8). */
export interface ComptesBancaires {
  comptes: CompteBancaire[]
  compte_actuel: CompteBancaire | null
}

export function fetchComptesBancaires(id: number): Promise<ComptesBancaires> {
  return request<ComptesBancaires>(`/api/agents/${id}/comptes-bancaires/`)
}
