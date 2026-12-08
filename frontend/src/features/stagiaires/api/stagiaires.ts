import type {
  Changement,
  Doublon as DoublonRegistre,
  Identite,
  Periode,
  PeriodeFiche,
  Personne,
  Reprise,
  StatutPeriode,
} from '@/features/registres/api/registres'
import { request, upload } from '@/shared/utils/http'

/** An internship (interns D2). */
export interface Stage extends Periode {
  stagiaire: number
  stagiaire_nom: string
  type: number
  type_nom: string
  etablissement: string
  filiere: string
  unite: number
  unite_nom: string
  encadreur: { id: number; matricule: string; nom: string }
  /** « ATS/2026/0001 » once the certificate is issued (D14), else empty. */
  numero_attestation: string
  date_attestation: string | null
  attestation_par_nom: string | null
  /** USD a month; the key is absent for those who do not read the allowances (D19). */
  prime?: string | null
}

export type StageFiche = Stage & PeriodeFiche

/** The intern's page (D10); the keys a profile may not read are absent (D19). */
export interface Stagiaire extends Personne {
  stages: StageFiche[]
}

export interface StageSaisie {
  type: number | null
  etablissement: string
  filiere: string
  unite: number | null
  encadreur: number | null
  date_debut: string | null
  date_fin: string | null
  prime: string | null
  soumettre: boolean
}

export interface Doublon extends DoublonRegistre {
  stages: number
}

export interface FiltresStages {
  q?: string
  etablissement?: string
  unite?: number
  type?: number
  statut?: StatutPeriode
  page?: number
  taille?: number
}

export interface PageStages {
  count: number
  next: string | null
  previous: string | null
  results: Stage[]
}

/** One line of « Primes du mois » (D16); amounts in USD. */
export interface LignePrime {
  stage: number
  stagiaire: number
  stagiaire_nom: string
  type_nom: string
  unite_nom: string
  /** The days counted in the month. */
  du: string
  au: string
  jours: number
  prime: string
  montant: string
}

export interface PrimesDuMois {
  /** YYYY-MM. */
  mois: string
  debut: string
  fin: string
  /** Calendar days of the month. */
  jours: number
  lignes: LignePrime[]
  total: string
}

const BASE = '/api/stagiaires/'
const stageUrl = (stage: Pick<Stage, 'id' | 'stagiaire'>) =>
  `${BASE}${stage.stagiaire}/stages/${stage.id}/`

export function fetchStages(filtres: FiltresStages = {}): Promise<PageStages> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filtres)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const query = params.toString()
  return request<PageStages>(`${BASE}${query ? `?${query}` : ''}`)
}

export function fetchStagiaire(id: number): Promise<Stagiaire> {
  return request<Stagiaire>(`${BASE}${id}/`)
}

/** The interns already registered with this name and birth date (D4). */
export function fetchDoublons(nom: string, date_naissance: string): Promise<Doublon[]> {
  return request<Doublon[]>(`${BASE}doublons/?${new URLSearchParams({ nom, date_naissance })}`)
}

export function fetchEtablissements(): Promise<string[]> {
  return request<string[]>(`${BASE}etablissements/`)
}

export function fetchEngagement(id: number): Promise<Reprise> {
  return request<Reprise>(`${BASE}${id}/engagement/`)
}

const moisQuery = (mois: string | null) => (mois ? `?mois=${mois}` : '')

export function fetchPrimes(mois: string | null): Promise<PrimesDuMois> {
  return request<PrimesDuMois>(`${BASE}primes/${moisQuery(mois)}`)
}

/** The Excel file, a plain link: the session cookie goes with it. */
export function exportPrimesUrl(mois: string | null): string {
  return `${BASE}primes/export/${moisQuery(mois)}`
}

// Every write answers with the intern's page.

export function ajouterStagiaire(
  identite: Partial<Identite>,
  stage: StageSaisie,
): Promise<Stagiaire> {
  return request<Stagiaire>(BASE, { method: 'POST', body: { ...identite, stage } })
}

export function corrigerStagiaire(id: number, identite: Partial<Identite>): Promise<Stagiaire> {
  return request<Stagiaire>(`${BASE}${id}/`, { method: 'PATCH', body: identite })
}

export function ajouterStage(stagiaireId: number, stage: StageSaisie): Promise<Stagiaire> {
  return request<Stagiaire>(`${BASE}${stagiaireId}/stages/`, { method: 'POST', body: stage })
}

export function corrigerStage(ancien: Stage, stage: StageSaisie): Promise<Stagiaire> {
  return request<Stagiaire>(stageUrl(ancien), { method: 'PATCH', body: stage })
}

/** Submits a new last day, or the last rejected one corrected (D6). */
export function changerFin(
  stage: Stage,
  data: { date_fin: string | null; motif: string },
  changement: Changement | null = null,
): Promise<Stagiaire> {
  const suite = changement ? `${changement.id}/` : ''
  return request<Stagiaire>(`${stageUrl(stage)}changements/${suite}`, {
    method: changement ? 'PATCH' : 'POST',
    body: data,
  })
}

export function annulerStage(stage: Stage, motif_annulation: string): Promise<Stagiaire> {
  return request<Stagiaire>(`${stageUrl(stage)}annulation/`, {
    method: 'POST',
    body: { motif_annulation },
  })
}

/** Issues the certificate, once (D14). */
export function etablirAttestation(stage: Stage): Promise<Stagiaire> {
  return request<Stagiaire>(`${stageUrl(stage)}attestation/`, { method: 'POST' })
}

export function deposerDocument(
  stagiaireId: number,
  titre: string,
  fichier: File,
): Promise<Stagiaire> {
  const form = new FormData()
  form.append('titre', titre)
  form.append('fichier', fichier, fichier.name)
  return upload<Stagiaire>(`${BASE}${stagiaireId}/documents/`, form)
}

export function retirerDocument(
  stagiaireId: number,
  id: number,
  motif: string,
): Promise<Stagiaire> {
  return request<Stagiaire>(`${BASE}${stagiaireId}/documents/${id}/retrait/`, {
    method: 'POST',
    body: { motif },
  })
}

export function documentStagiaireUrl(stagiaireId: number, id: number): string {
  return `${BASE}${stagiaireId}/documents/${id}/fichier/`
}
