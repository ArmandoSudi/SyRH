import type { OperationEvenement } from '@/features/agents/api/evenements'
import type { TypeMime } from '@/features/agents/api/documents'
import { request, upload } from '@/shared/utils/http'

/** An internship's status, computed on the day (interns D8). */
export type StatutStage =
  'brouillon' | 'soumis' | 'rejete' | 'a_venir' | 'en_cours' | 'termine' | 'annule'

export const STATUTS_STAGE: { value: StatutStage; label: string }[] = [
  { value: 'brouillon', label: 'Brouillon' },
  { value: 'soumis', label: 'Soumis' },
  { value: 'rejete', label: 'Rejeté' },
  { value: 'a_venir', label: 'À venir' },
  { value: 'en_cours', label: 'En cours' },
  { value: 'termine', label: 'Terminé' },
  { value: 'annule', label: 'Annulé' },
]

export function statutStageSeverity(statut: StatutStage): string {
  switch (statut) {
    case 'en_cours':
      return 'success'
    case 'soumis':
    case 'a_venir':
      return 'info'
    case 'rejete':
      return 'danger'
    default:
      return 'secondary'
  }
}

/** An internship (interns D2). */
export interface Stage {
  id: number
  stagiaire: number
  stagiaire_nom: string
  type: number
  type_nom: string
  etablissement: string
  filiere: string
  unite: number
  unite_nom: string
  encadreur: { id: number; matricule: string; nom: string }
  /** YYYY-MM-DD, as first entered. */
  date_debut: string
  date_fin: string
  /** The actual last day, changes validated since included (D6). */
  fin: string
  statut: StatutStage
  statut_libelle: string
  date_annulation: string | null
  motif_annulation: string
  annule_par_nom: string | null
  /** « ATS/2026/0001 » once the certificate is issued (D14), else empty. */
  numero_attestation: string
  date_attestation: string | null
  attestation_par_nom: string | null
  operation: OperationEvenement | null
  /** USD a month; the key is absent for those who do not read the allowances (D19). */
  prime?: string | null
}

/** A new last day with its reason (D6). */
export interface Changement {
  id: number
  date_fin: string
  motif: string
  auteur_nom: string | null
  date_creation: string
  operation: OperationEvenement | null
}

export interface StageFiche extends Stage {
  changements: Changement[]
}

export interface DocumentStagiaire {
  id: number
  titre: string
  nom_original: string
  type_mime: TypeMime
  taille: number
  date_creation: string
  cree_par_nom: string | null
  retire: boolean
  motif_retrait: string
  date_retrait: string | null
  retire_par_nom: string | null
}

export interface Identite {
  nom: string
  postnom: string
  prenom: string
  sexe: 'M' | 'F' | ''
  date_naissance: string | null
  lieu_naissance: string
  nationalite: string
  telephone: string
  courriel: string
}

/** The intern's page (D10); the keys a profile may not read are absent (D19). */
export interface Stagiaire extends Omit<Identite, 'telephone' | 'courriel'> {
  id: number
  nom_complet: string
  telephone?: string
  courriel?: string
  /** Hired since (D17). */
  agent: { id: number; matricule: string } | null
  /** Only the chef and the Direction RH still correct the identity (D5). */
  identite_fixe: boolean
  stages: StageFiche[]
  documents?: DocumentStagiaire[]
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

export interface Doublon {
  id: number
  nom: string
  date_naissance: string
  lieu_naissance: string
  stages: number
}

export interface FiltresStages {
  q?: string
  etablissement?: string
  unite?: number
  type?: number
  statut?: StatutStage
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

/** What fills in « Engager un agent » (D17). */
export interface EngagementStagiaire extends Identite {
  id: number
  nom_complet: string
  date_naissance: string
  /** The last day of their last validated internship. */
  dernier_jour: string | null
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

export function fetchEngagement(id: number): Promise<EngagementStagiaire> {
  return request<EngagementStagiaire>(`${BASE}${id}/engagement/`)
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

/** « 150,50 USD ». */
export function formatUsd(montant: string | number): string {
  const texte = Number(montant).toLocaleString('fr-FR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  return `${texte} USD`
}
