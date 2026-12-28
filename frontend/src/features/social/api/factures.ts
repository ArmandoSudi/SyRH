import type { Devise } from '@/features/social/api/tarifs'
import type { StatutOperation } from '@/features/validations/api/validations'
import { fetchFichier, request, upload, type Fichier } from '@/shared/utils/http'

// The providers' invoices (specs/2026-12-28-invoice-entry). Amounts are decimal strings.

/** « En saisie », « Annulée », or the status of its circuit once submitted. */
export type EtatFacture = 'saisie' | 'annulee' | StatutOperation

export interface FactureSaisie {
  prestataire: number | null
  numero: string
  /** YYYY-MM. */
  mois: string | null
  date_facture: string | null
  devise: Devise | null
  /** What the provider wrote, never the sum of the lines (D5). */
  total_annonce: string | null
}

export interface Facture extends FactureSaisie {
  id: number
  prestataire: number
  prestataire_nom: string
  mois: string
  date_facture: string
  devise: Devise
  total_annonce: string
  etat: EtatFacture
  etat_libelle: string
  motif_annulation: string
  fichier_nom: string
  nombre: number
  somme: string
  auteur: string | null
  /** Being entered, or rejected: nothing else may change. */
  modifiable: boolean
  /** Once submitted; before, the control gives it. */
  a_payer: string | null
  /** The agents' share in percent, kept at the submission; null: none (agent share D8). */
  quote_part: number | null
  /** Why it was rejected, until it is submitted again. */
  dernier_motif: string | null
  peut_soumettre: boolean
}

/** A line as the provider wrote it, right or wrong (D4). */
export interface LigneSaisie {
  numero_bon: string
  patient: string
  date_soins: string | null
  code: string
  libelle: string
  quantite: string | null
  prix_unitaire: string | null
  montant: string | null
}

export interface Ligne extends LigneSaisie {
  id: number
  rang: number
  date_soins: string
  quantite: string
  prix_unitaire: string
  montant: string
  /** Social's own decision, in place of the control's (dispute statement D1). */
  admis: string | null
  motif_admis: string
}

export interface Anomalie {
  code: string
  libelle: string
  message: string
}

/** A line that does not agree, with what the control admits and contests (invoice control D6). */
export interface LigneControlee extends Ligne {
  bon: number | null
  /** What counts: the decision, or what the control admits. */
  retenu: string
  conteste: string
  anomalies: Anomalie[]
}

/** Computed at each reading, never stored (invoice control D1). */
export interface Controle {
  count: number
  results: LigneControlee[]
  totaux: {
    somme: string
    a_payer: string
    conteste: string
    /** Of the total written, above the sum of the lines or below. */
    ecart_total: string
    lignes: number
    en_anomalie: number
  }
  anomalies: { code: string; libelle: string; nombre: number }[]
  /** Why the Direction RH would approve it too, or "". */
  approbation: string
}

export interface FiltresFactures {
  q: string
  prestataire: number | null
  mois: string | null
  etat: EtatFacture | null
  page: number
}

const FACTURES = '/api/social/factures/'
const LIGNES = '/api/social/lignes-facture/'

function query(params: object): string {
  const lues = Object.entries(params).filter(([, v]) => v !== null && v !== undefined && v !== '')
  return new URLSearchParams(lues.map(([k, v]) => [k, String(v)])).toString()
}

export function fetchFactures(f: FiltresFactures): Promise<{ count: number; results: Facture[] }> {
  return request(`${FACTURES}?${query(f)}`)
}

export function fetchFacture(id: number): Promise<Facture> {
  return request<Facture>(`${FACTURES}${id}/`)
}

/** With its file, both are saved or neither. */
export function creerFacture(data: FactureSaisie, fichier: File | null): Promise<Facture> {
  if (!fichier) return request<Facture>(FACTURES, { method: 'POST', body: data })
  const form = new FormData()
  for (const [nom, valeur] of Object.entries(data)) if (valeur !== null) form.append(nom, valeur)
  form.append('fichier', fichier)
  return upload<Facture>(FACTURES, form)
}

export function corrigerFacture(id: number, data: FactureSaisie): Promise<Facture> {
  return request<Facture>(`${FACTURES}${id}/`, { method: 'PATCH', body: data })
}

export function annulerFacture(id: number, motif: string): Promise<Facture> {
  return request<Facture>(`${FACTURES}${id}/annuler/`, { method: 'POST', body: { motif } })
}

/** The lines of a file, in place of those already there (D6). */
export function importerLignes(id: number, fichier: File): Promise<Facture> {
  const form = new FormData()
  form.append('fichier', fichier)
  return upload<Facture>(`${FACTURES}${id}/importer/`, form)
}

export function fetchLignes(
  id: number,
  filtres: { q: string; page: number },
): Promise<{ count: number; results: Ligne[] }> {
  return request(`${FACTURES}${id}/lignes/?${query(filtres)}`)
}

export function fetchControle(
  id: number,
  filtres: { anomalie: string | null; page: number },
): Promise<Controle> {
  return request<Controle>(`${FACTURES}${id}/controle/?${query(filtres)}`)
}

export function soumettreFacture(id: number): Promise<Facture> {
  return request<Facture>(`${FACTURES}${id}/soumettre/`, { method: 'POST' })
}

/** The statement of disputes for the provider, once validated (dispute statement D8). */
export function fetchReleve(id: number): Promise<Fichier> {
  return fetchFichier(`${FACTURES}${id}/releve/`)
}

/** The amount Social admits, with its reason; null goes back to the control. */
export function deciderLigne(id: number, admis: string | null, motif: string): Promise<Ligne> {
  return request<Ligne>(`${LIGNES}${id}/decision/`, { method: 'PATCH', body: { admis, motif } })
}

/** The statement of differences, in Excel (invoice control D10). */
export function fetchEcartsFacture(id: number): Promise<Fichier> {
  return fetchFichier(`${FACTURES}${id}/ecarts/`)
}

export function fetchLignesExcel(id: number): Promise<Fichier> {
  return fetchFichier(`${FACTURES}${id}/excel/`)
}

export function fetchModeleFacture(prestataire: number): Promise<Fichier> {
  return fetchFichier(`${FACTURES}modele/?prestataire=${prestataire}`)
}

export function ajouterLigne(facture: number, ligne: LigneSaisie): Promise<Ligne> {
  return request<Ligne>(LIGNES, { method: 'POST', body: { facture, ...ligne } })
}

export function corrigerLigne(id: number, ligne: LigneSaisie): Promise<Ligne> {
  return request<Ligne>(`${LIGNES}${id}/`, { method: 'PATCH', body: ligne })
}

export function retirerLigne(id: number): Promise<void> {
  return request(`${LIGNES}${id}/retirer/`, { method: 'POST' })
}
