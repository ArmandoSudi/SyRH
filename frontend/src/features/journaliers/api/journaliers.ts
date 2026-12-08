import type {
  Changement,
  Doublon,
  Identite,
  NouvelleFin,
  Periode,
  PeriodeFiche,
  Personne,
  Reprise,
  StatutPeriode,
} from '@/features/registres/api/registres'
import { request, upload } from '@/shared/utils/http'

/** An engagement (day labourers D2). */
export interface Engagement extends Periode {
  journalier: number
  journalier_nom: string
  unite: number
  unite_nom: string
  tache: string
  /** USD a day; the key is absent for those who do not read the amounts (D18). */
  taux?: string
}

export type EngagementFiche = Engagement & PeriodeFiche

/** The day labourer's page (D17). */
export interface Journalier extends Personne {
  engagements: EngagementFiche[]
}

export interface EngagementSaisie {
  unite: number | null
  tache: string
  date_debut: string | null
  date_fin: string | null
  taux: string | null
  soumettre: boolean
}

export interface FiltresEngagements {
  q?: string
  tache?: string
  unite?: number
  statut?: StatutPeriode
  page?: number
  taille?: number
}

export interface PageEngagements {
  count: number
  next: string | null
  previous: string | null
  results: Engagement[]
}

const BASE = '/api/journaliers/'
const engagementUrl = (e: Pick<Engagement, 'id' | 'journalier'>) =>
  `${BASE}${e.journalier}/engagements/${e.id}/`

export function fetchEngagements(filtres: FiltresEngagements = {}): Promise<PageEngagements> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filtres)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const query = params.toString()
  return request<PageEngagements>(`${BASE}${query ? `?${query}` : ''}`)
}

export function fetchJournalier(id: number): Promise<Journalier> {
  return request<Journalier>(`${BASE}${id}/`)
}

/** The day labourers already registered with this name and birth date (D3). */
export function fetchDoublons(nom: string, date_naissance: string): Promise<Doublon[]> {
  return request<Doublon[]>(`${BASE}doublons/?${new URLSearchParams({ nom, date_naissance })}`)
}

/** The tasks already used (D2). */
export function fetchTaches(): Promise<string[]> {
  return request<string[]>(`${BASE}taches/`)
}

/** What fills in « Engager un agent » (D15). */
export function fetchReprise(id: number): Promise<Reprise> {
  return request<Reprise>(`${BASE}${id}/engagement/`)
}

// Every write answers with the day labourer's page.

export function ajouterJournalier(
  identite: Partial<Identite>,
  engagement: EngagementSaisie,
): Promise<Journalier> {
  return request<Journalier>(BASE, { method: 'POST', body: { ...identite, engagement } })
}

export function corrigerJournalier(id: number, identite: Partial<Identite>): Promise<Journalier> {
  return request<Journalier>(`${BASE}${id}/`, { method: 'PATCH', body: identite })
}

export function ajouterEngagement(id: number, engagement: EngagementSaisie): Promise<Journalier> {
  return request<Journalier>(`${BASE}${id}/engagements/`, { method: 'POST', body: engagement })
}

export function corrigerEngagement(
  ancien: Engagement,
  engagement: EngagementSaisie,
): Promise<Journalier> {
  return request<Journalier>(engagementUrl(ancien), { method: 'PATCH', body: engagement })
}

/** Submits a new last day, or the last rejected one corrected (D5). */
export function changerFin(
  engagement: Engagement,
  data: NouvelleFin,
  changement: Changement | null = null,
): Promise<Journalier> {
  const suite = changement ? `${changement.id}/` : ''
  return request<Journalier>(`${engagementUrl(engagement)}changements/${suite}`, {
    method: changement ? 'PATCH' : 'POST',
    body: data,
  })
}

export function annulerEngagement(
  engagement: Engagement,
  motif_annulation: string,
): Promise<Journalier> {
  return request<Journalier>(`${engagementUrl(engagement)}annulation/`, {
    method: 'POST',
    body: { motif_annulation },
  })
}

export function deposerDocument(id: number, titre: string, fichier: File): Promise<Journalier> {
  const form = new FormData()
  form.append('titre', titre)
  form.append('fichier', fichier, fichier.name)
  return upload<Journalier>(`${BASE}${id}/documents/`, form)
}

export function retirerDocument(id: number, document: number, motif: string): Promise<Journalier> {
  return request<Journalier>(`${BASE}${id}/documents/${document}/retrait/`, {
    method: 'POST',
    body: { motif },
  })
}

export function documentUrl(id: number, document: number): string {
  return `${BASE}${id}/documents/${document}/fichier/`
}
