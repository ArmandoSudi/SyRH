import type { EtatPeriode } from '@/features/paie/api/periodes'
import type { StatutOperation } from '@/features/validations/api/validations'
import { fetchFichier, request, upload, type Fichier } from '@/shared/utils/http'

// The parallel run: SyRH's pay beside the official one (specs/2026-12-22-parallel-run). Amounts are
// decimal strings in USD.

export type CauseDouble = 'syrh' | 'officielle' | 'regle' | 'arrondi' | 'autre'

export const CAUSES: { value: CauseDouble; label: string }[] = [
  { value: 'syrh', label: 'Erreur dans SyRH' },
  { value: 'officielle', label: 'Erreur de la paie officielle' },
  { value: 'regle', label: 'Règle différente' },
  { value: 'arrondi', label: 'Arrondi' },
  { value: 'autre', label: 'Autre' },
]

export interface Explication {
  id: number
  cause: CauseDouble
  cause_libelle: string
  motif: string
  auteur: string | null
  le: string
  /** False once either amount has changed: it must be written again (D16). */
  valable: boolean
}

export interface EcartDouble {
  poste: string
  libelle: string
  nature: string
  /** null: that payroll does not pay the agent. */
  syrh: string | null
  officiel: string | null
  /** Official less SyRH. */
  ecart: string
  /** What it changes in the net pay. */
  effet: string
  explication: Explication | null
}

export interface AgentDouble {
  agent: number
  matricule: string
  agent_nom: string
  unite: number | null
  unite_nom: string
  /** The agent's unit and those above it. */
  unites: number[]
  net_syrh: string | null
  net_officiel: string | null
  ecart: string
  ecarts: EcartDouble[]
}

export interface PosteDouble {
  poste: string
  libelle: string
  nature: string
  agents: number
  a_expliquer: number
  ecart: string
  effet: string
}

export interface ImportOfficiel {
  importe_le: string
  importe_par: string | null
  agents: number
  net: string
}

/** What the page and the approvers read of a month compared. */
export interface ResumeDouble {
  mois: string
  totaux: {
    syrh: { agents: number; net: string }
    officiel: { agents: number; net: string }
    ecart: string
  }
  compares: number
  differents: number
  ecarts: number
  a_expliquer: number
  causes: { cause: CauseDouble; libelle: string; ecarts: number; effet: string }[]
}

export interface Comparaison extends ResumeDouble {
  etat: EtatPeriode
  /** null while the official figures are not imported: nothing is compared. */
  officiel: ImportOfficiel | null
  /** SyRH's side is the saved payslips; else it is computed at each display. */
  enregistre: boolean
  incomplets: { agent: number; matricule: string; agent_nom: string; problemes: string[] }[]
  postes: PosteDouble[]
  agents: AgentDouble[]
}

export interface MoisDouble {
  mois: string
  etat: EtatPeriode
  officiel: ImportOfficiel | null
  /** Of a closed month with both figures. */
  comparaison: ResumeDouble | null
}

export interface Bascule {
  operation: number
  /** The first month SyRH pays, YYYY-MM. */
  mois: string
  statut: StatutOperation
  statut_libelle: string
  soumise_par: string | null
  soumise_le: string | null
  motif_rejet: string
  resume: ResumeDouble[]
}

export interface DoublePaie {
  double: {
    premier_mois: string
    demarree_le: string
    demarree_par: string | null
    /** Why nothing can change now; "" when it can. */
    verrou: string
    annulable: boolean
  } | null
  /** The months it can start with, when there is none. */
  mois_possibles: string[]
  mois?: MoisDouble[]
  /** What the switch still waits for. */
  manques?: string[]
  bascule?: Bascule | null
}

export interface ErreurImport {
  ligne: number
  colonne: string
  message: string
}

export interface FiltresDouble {
  unite: number | null
  poste: string | null
  etat: 'a_expliquer' | 'expliques' | null
}

const BASE = '/api/paie/double/'

export function fetchDouble(): Promise<DoublePaie> {
  return request<DoublePaie>(BASE)
}

export function demarrerDouble(mois: string): Promise<DoublePaie> {
  return request<DoublePaie>(BASE, { method: 'POST', body: { mois } })
}

export function annulerDouble(): Promise<DoublePaie> {
  return request<DoublePaie>(BASE, { method: 'DELETE' })
}

export function fetchComparaison(mois: string): Promise<Comparaison> {
  return request<Comparaison>(`${BASE}${mois}/`)
}

export function fetchModele(mois: string): Promise<Fichier> {
  return fetchFichier(`${BASE}${mois}/modele/`)
}

/** An ApiError whose body has `erreurs` when cells are wrong: nothing is saved then. */
export function importerOfficiel(mois: string, fichier: File): Promise<Comparaison> {
  const form = new FormData()
  form.append('fichier', fichier)
  return upload<Comparaison>(`${BASE}${mois}/import/`, form)
}

export function fetchDoubleFichier(
  format: 'pdf' | 'excel',
  mois: string,
  filtres: FiltresDouble,
): Promise<Fichier> {
  const params = new URLSearchParams()
  for (const [nom, valeur] of Object.entries(filtres)) {
    if (valeur) params.set(nom, String(valeur))
  }
  return fetchFichier(`${BASE}${mois}/fichier/${format}/?${params}`)
}

/** The same explanation of an item for one or several agents (D15). */
export function expliquer(
  mois: string,
  data: { poste: string; agents: number[]; cause: CauseDouble; motif: string },
): Promise<{ nombre: number }> {
  return request(`${BASE}${mois}/explications/`, { method: 'POST', body: data })
}

export function retirerExplication(id: number): Promise<void> {
  return request(`${BASE}explications/${id}/`, { method: 'DELETE' })
}

export function soumettreBascule(): Promise<{ operation: number }> {
  return request(`${BASE}bascule/`, { method: 'POST' })
}
