import { request } from '@/shared/utils/http'

/** « Administration › Messagerie » (payslips by email D1 to D4, D14). */

export type Securite = 'aucune' | 'starttls' | 'ssl'
export type Source = 'syrh' | 'environnement' | 'console'

export interface ParametresMessagerie {
  hote: string
  port: number
  securite: Securite
  utilisateur: string
  expediteur_adresse: string
  expediteur_nom: string
  /** The password is never sent back: only whether one is saved (D2). */
  mot_de_passe_defini: boolean
  modifie_le: string
  modifie_par: string | null
}

export interface Messagerie {
  parametres: ParametresMessagerie | null
  source: Source
  source_libelle: string
  securites: { valeur: Securite; libelle: string }[]
  adresse_essai: string
}

export interface MessagerieSaisie {
  hote: string
  port: number | null
  securite: Securite
  utilisateur: string
  /** Empty keeps the saved password. */
  mot_de_passe: string
  effacer_mot_de_passe: boolean
  expediteur_adresse: string
  expediteur_nom: string
}

export interface Essai {
  envoye: boolean
  message: string
}

const URL = '/api/messagerie/'

export function fetchMessagerie(): Promise<Messagerie> {
  return request<Messagerie>(URL)
}

export function enregistrerMessagerie(saisie: MessagerieSaisie): Promise<Messagerie> {
  return request<Messagerie>(URL, { method: 'PUT', body: saisie })
}

export function oublierMessagerie(): Promise<Messagerie> {
  return request<Messagerie>(URL, { method: 'DELETE' })
}

export function essayerMessagerie(saisie: MessagerieSaisie, adresse: string): Promise<Essai> {
  return request<Essai>(`${URL}essai/`, { method: 'POST', body: { ...saisie, adresse } })
}
