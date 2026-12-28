import { request } from '@/shared/utils/http'

/** A training of the catalogue (training catalogue D1). */
export interface Formation {
  id: number
  intitule: string
  domaine: string
  objectifs: string
  competences: string
  duree_heures: number | null
  /** False: taken out of the catalogue (D5). */
  actif: boolean
}

export type TypeOrganisme = 'interne' | 'public' | 'prive' | 'international'

export interface Organisme {
  id: number
  nom: string
  type: TypeOrganisme
  type_libelle: string
  ville: string
  pays: string
  contact: string
  telephone: string
  courriel: string
  actif: boolean
}

export type FormationSaisie = Omit<Formation, 'id'>
export type OrganismeSaisie = Omit<Organisme, 'id' | 'type' | 'type_libelle'> & {
  type: TypeOrganisme | null
}

export const TYPES_ORGANISME: { value: TypeOrganisme; label: string }[] = [
  { value: 'interne', label: 'Interne' },
  { value: 'public', label: 'Public' },
  { value: 'prive', label: 'Privé' },
  { value: 'international', label: 'International' },
]

const CATALOGUE = '/api/formation/catalogue/'
const ORGANISMES = '/api/formation/organismes/'

/** Creates the row, or corrects the one given. */
function enregistrer<T>(url: string, id: number | null, body: object): Promise<T> {
  return id === null
    ? request<T>(url, { method: 'POST', body })
    : request<T>(`${url}${id}/`, { method: 'PATCH', body })
}

export const fetchFormations = () => request<Formation[]>(CATALOGUE)
export const fetchOrganismes = () => request<Organisme[]>(ORGANISMES)
export const enregistrerFormation = (id: number | null, body: Partial<FormationSaisie>) =>
  enregistrer<Formation>(CATALOGUE, id, body)
export const enregistrerOrganisme = (id: number | null, body: Partial<OrganismeSaisie>) =>
  enregistrer<Organisme>(ORGANISMES, id, body)
