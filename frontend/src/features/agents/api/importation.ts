import { ApiError, request, upload } from '@/shared/utils/http'

/** Importing existing files from the template (data import D13, D15). */

const BASE = '/api/agents/import/'

export const MODELE_URL = `${BASE}modele/`

export type CompteImport =
  'agents' | 'coordonnees' | 'contrats' | 'affectations' | 'classements' | 'conjoints' | 'enfants'

export interface ErreurImport {
  feuille: string
  /** The row number as Excel shows it. */
  ligne: number
  /** The column title, empty for the whole row. */
  colonne: string
  message: string
}

export interface ResultatImport {
  comptes: Record<CompteImport, number>
  erreurs: ErreurImport[]
  enregistre: boolean
}

export interface ImportPasse {
  id: number
  nom_fichier: string
  date: string
  auteur: string | null
  comptes: Record<CompteImport, number>
}

function formulaire(fichier: File): FormData {
  const form = new FormData()
  form.append('fichier', fichier)
  return form
}

/** Dry run: the counts or every error, nothing saved (D7). */
export function verifierImport(fichier: File): Promise<ResultatImport> {
  return upload<ResultatImport>(`${BASE}verifier/`, formulaire(fichier))
}

/** Import, all or nothing (D8): a file with errors answers 400 with the same result. */
export async function importer(fichier: File): Promise<ResultatImport> {
  try {
    return await upload<ResultatImport>(BASE, formulaire(fichier))
  } catch (e) {
    const body = e instanceof ApiError ? e.body : undefined
    if (body && typeof body === 'object' && 'erreurs' in body) return body as ResultatImport
    throw e
  }
}

/** The past imports, newest first (D14). */
export function fetchHistorique(): Promise<ImportPasse[]> {
  return request<ImportPasse[]>(`${BASE}historique/`)
}
