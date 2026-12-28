import { request } from '@/shared/utils/http'

export type TypePrestataire = 'hopital' | 'pharmacie' | 'laboratoire' | 'optique'
/** Worked out by the API from the dates of the agreements (hospitals and providers D11). */
export type EtatConvention = 'en_vigueur' | 'a_venir' | 'terminee' | 'aucune'

export interface Convention {
  id: number
  prestataire: number
  numero: string
  date_debut: string
  /** The last day covered; null when the agreement has no end (D7). */
  date_fin: string | null
  etat: EtatConvention
  etat_libelle: string
}

export interface Prestataire {
  id: number
  type: TypePrestataire
  type_libelle: string
  code: string
  nom: string
  adresse: string
  ville: string
  contact: string
  telephone: string
  courriel: string
  etat: EtatConvention
  etat_libelle: string
  /** Newest first. */
  conventions: Convention[]
}

export interface ConventionSaisie {
  numero: string
  date_debut: string | null
  date_fin: string | null
}

export type PrestataireSaisie = Pick<
  Prestataire,
  'code' | 'nom' | 'adresse' | 'ville' | 'contact' | 'telephone' | 'courriel'
> & {
  type: TypePrestataire | null
  /** The first agreement, on creation only (D19). */
  convention?: ConventionSaisie | null
}

export const TYPES: { value: TypePrestataire; label: string }[] = [
  { value: 'hopital', label: 'Hôpital' },
  { value: 'pharmacie', label: 'Pharmacie' },
  { value: 'laboratoire', label: 'Laboratoire' },
  { value: 'optique', label: 'Optique' },
]

export const ETATS: { value: EtatConvention; label: string }[] = [
  { value: 'en_vigueur', label: 'En vigueur' },
  { value: 'a_venir', label: 'À venir' },
  { value: 'terminee', label: 'Terminée' },
  { value: 'aucune', label: 'Aucune' },
]

export const ETAT_SEVERITE: Record<EtatConvention, string> = {
  en_vigueur: 'success',
  a_venir: 'info',
  terminee: 'warn',
  aucune: 'secondary',
}

const PRESTATAIRES = '/api/social/prestataires/'
const CONVENTIONS = '/api/social/conventions/'

export function fetchPrestataires(): Promise<Prestataire[]> {
  return request<Prestataire[]>(PRESTATAIRES)
}

export function creerPrestataire(body: PrestataireSaisie): Promise<Prestataire> {
  return request<Prestataire>(PRESTATAIRES, { method: 'POST', body })
}

export function corrigerPrestataire(id: number, body: PrestataireSaisie): Promise<Prestataire> {
  return request<Prestataire>(`${PRESTATAIRES}${id}/`, { method: 'PATCH', body })
}

export function creerConvention(
  prestataire: number,
  convention: ConventionSaisie,
): Promise<Convention> {
  return request<Convention>(CONVENTIONS, { method: 'POST', body: { prestataire, ...convention } })
}

export function corrigerConvention(id: number, body: ConventionSaisie): Promise<Convention> {
  return request<Convention>(`${CONVENTIONS}${id}/`, { method: 'PATCH', body })
}
