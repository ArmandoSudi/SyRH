import { fetchFichier, request, upload, type Fichier } from '@/shared/utils/http'

// The price lists of the providers (specs/2026-12-23-tariff-grid). Prices are decimal strings.

export type Devise = 'USD' | 'CDF'
export const DEVISES: Devise[] = ['USD', 'CDF']

export interface Grille {
  id: number
  prestataire: number
  date_effet: string
  /** Its last day, when another version follows. */
  fin: string | null
  /** In use, and applying today. */
  en_vigueur: boolean
  etat: 'en_usage' | 'remplacee' | 'annulee'
  etat_libelle: string
  origine: 'import' | 'copie' | 'vide'
  origine_libelle: string
  fichier_nom: string
  nombre: number
  auteur: string | null
  date_creation: string
}

export interface GrilleDetail extends Grille {
  categories: string[]
}

export interface ActeSaisie {
  code: string
  libelle: string
  categorie: string
  prix: string | null
  devise: Devise | null
}

export interface Acte extends ActeSaisie {
  id: number
  grille: number
  prix: string
  devise: Devise
}

export interface PageActes {
  count: number
  results: Acte[]
}

export interface FiltresActes {
  q?: string
  categorie?: string | null
  page?: number
}

type ActeCompare = Omit<Acte, 'id' | 'grille'>

/** What changes from the version before (D14, D16). */
export interface Ecarts {
  /** The start of the version compared with; null when there is none. */
  reference: string | null
  ajoutes: ActeCompare[]
  retires: ActeCompare[]
  prix: (ActeCompare & {
    prix_avant: string
    devise_avant: Devise
    /** null when the currency changes. */
    ecart: string | null
    pourcentage: string | null
  })[]
  textes: {
    code: string
    libelle: string
    categorie: string
    libelle_avant: string
    categorie_avant: string
  }[]
  inchanges: number
}

export interface Apercu extends Ecarts {
  nombre: number
  /** A version in use starts the same day: saving replaces it (D2). */
  remplace: boolean
  empreinte: string
}

export interface ErreurFichier {
  ligne: number
  colonne: string
  message: string
}

const GRILLES = '/api/social/grilles/'
const TARIFS = '/api/social/tarifs/'

export function fetchGrilles(prestataire: number): Promise<Grille[]> {
  return request<Grille[]>(`${GRILLES}?prestataire=${prestataire}`)
}

export function fetchGrille(id: number): Promise<GrilleDetail> {
  return request<GrilleDetail>(`${GRILLES}${id}/`)
}

export function fetchActes(grille: number, filtres: FiltresActes): Promise<PageActes> {
  const params = new URLSearchParams()
  for (const [nom, valeur] of Object.entries(filtres)) {
    if (valeur) params.set(nom, String(valeur))
  }
  return request<PageActes>(`${GRILLES}${grille}/tarifs/?${params}`)
}

export function fetchEcarts(grille: number): Promise<Ecarts> {
  return request<Ecarts>(`${GRILLES}${grille}/comparaison/`)
}

export function fetchExcel(grille: number): Promise<Fichier> {
  return fetchFichier(`${GRILLES}${grille}/excel/`)
}

export function fetchModele(prestataire: number): Promise<Fichier> {
  return fetchFichier(`${GRILLES}modele/?prestataire=${prestataire}`)
}

export function creerGrille(
  prestataire: number,
  date_effet: string | null,
  depart: 'copie' | 'vide',
): Promise<GrilleDetail> {
  return request<GrilleDetail>(GRILLES, {
    method: 'POST',
    body: { prestataire, date_effet, depart },
  })
}

function formulaire(prestataire: number, date_effet: string, fichier: File): FormData {
  const form = new FormData()
  form.append('prestataire', String(prestataire))
  form.append('date_effet', date_effet)
  form.append('fichier', fichier)
  return form
}

/** What a file would change; saves nothing. */
export function voirFichier(prestataire: number, date: string, fichier: File): Promise<Apercu> {
  return upload<Apercu>(`${GRILLES}apercu/`, formulaire(prestataire, date, fichier))
}

/** The same file, saved, if nothing changed since `apercu`. */
export function importerGrille(
  prestataire: number,
  date: string,
  fichier: File,
  apercu: Apercu,
): Promise<GrilleDetail> {
  const form = formulaire(prestataire, date, fichier)
  form.append('empreinte', apercu.empreinte)
  form.append('remplacer', String(apercu.remplace))
  return upload<GrilleDetail>(`${GRILLES}importer/`, form)
}

export function changerDate(grille: number, date_effet: string | null): Promise<GrilleDetail> {
  return request<GrilleDetail>(`${GRILLES}${grille}/`, { method: 'PATCH', body: { date_effet } })
}

export function annulerGrille(grille: number): Promise<GrilleDetail> {
  return request<GrilleDetail>(`${GRILLES}${grille}/annuler/`, { method: 'POST' })
}

export function creerActe(grille: number, acte: ActeSaisie): Promise<Acte> {
  return request<Acte>(TARIFS, { method: 'POST', body: { grille, ...acte } })
}

export function corrigerActe(id: number, acte: ActeSaisie): Promise<Acte> {
  return request<Acte>(`${TARIFS}${id}/`, { method: 'PATCH', body: acte })
}

export function retirerActe(id: number): Promise<void> {
  return request(`${TARIFS}${id}/retirer/`, { method: 'POST' })
}
