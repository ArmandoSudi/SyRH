import { fetchFichier, request } from '@/shared/utils/http'

export type Genre = 'attestation' | 'decision' | 'courrier'

/** The texts of a template, or of a document before it is issued (document templates D1). */
export interface Textes {
  titre: string
  corps: string
  signataire: string
}

export interface ModeleDocument extends Textes {
  id: number
  code: string
  nom: string
  genre: Genre
  genre_libelle: string
  actif: boolean
  /** How many documents were issued: the code no longer changes from the first. */
  documents: number
}
export type ModeleSaisie = Omit<ModeleDocument, 'id' | 'genre' | 'genre_libelle' | 'documents'> & {
  genre: Genre | null
}

export interface Champ {
  nom: string
  libelle: string
  exemple: string
}

export interface DocumentEdite {
  id: number
  numero: string
  jour: string
  modele_nom: string
  titre: string
  motif_annulation: string
  auteur: string | null
}

export const GENRES: { value: Genre; label: string }[] = [
  { value: 'attestation', label: 'Attestation' },
  { value: 'decision', label: 'Décision' },
  { value: 'courrier', label: 'Courrier' },
]

const MODELES = '/api/editions/modeles/'
const DOCUMENTS = '/api/editions/documents/'

export const fetchModeles = () => request<ModeleDocument[]>(MODELES)
export const fetchChamps = () => request<Champ[]>(`${MODELES}champs/`)
export const enregistrerModele = (id: number | null, body: Partial<ModeleSaisie>) =>
  request<ModeleDocument>(id === null ? MODELES : `${MODELES}${id}/`, {
    method: id === null ? 'POST' : 'PATCH',
    body,
  })
/** The PDF of what is typed, for an invented agent. */
export function essayerModele({ titre, corps, signataire }: Textes) {
  const form = new FormData()
  for (const [nom, texte] of Object.entries({ titre, corps, signataire })) form.append(nom, texte)
  return fetchFichier(`${MODELES}essai/`, form)
}

export const fetchDocuments = (agent: number) =>
  request<DocumentEdite[]>(`${DOCUMENTS}?agent=${agent}`)
export const fetchModelesEnUsage = () =>
  request<{ id: number; nom: string; genre_libelle: string }[]>(`${DOCUMENTS}modeles/`)
export const preparerDocument = (agent: number, modele: number) =>
  request<Textes>(`${DOCUMENTS}preparer/`, { method: 'POST', body: { agent, modele } })
export const editerDocument = (body: Textes & { agent: number; modele: number }) =>
  request<DocumentEdite>(DOCUMENTS, { method: 'POST', body })
export const annulerDocument = (id: number, motif: string) =>
  request<DocumentEdite>(`${DOCUMENTS}${id}/annuler/`, { method: 'POST', body: { motif } })
export const fetchDocumentPdf = (id: number) => fetchFichier(`${DOCUMENTS}${id}/pdf/`)
