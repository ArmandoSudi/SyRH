import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** Worked out by the API from the dates (training sessions D4). */
export type EtatSession = 'prevue' | 'en_cours' | 'terminee' | 'annulee'

export interface Session {
  id: number
  formation: number
  formation_intitule: string
  organisme: number
  organisme_nom: string
  a_distance: boolean
  ville: string
  pays: string
  /** « Genève, Suisse », or « À distance ». */
  lieu: string
  a_l_etranger: boolean
  date_debut: string
  date_fin: string
  heures: number
  /** The whole session's; null while unknown. */
  cout: string | null
  devise: 'USD' | 'CDF'
  taux: string | null
  places: number | null
  etat: EtatSession
  etat_libelle: string
  motif_annulation: string
  /** The agents who take a place, and those validated. */
  inscrits: number
  valides: number
}

export interface Participant {
  id: number
  agent: number
  agent_nom: string
  matricule: string
  unite: string | null
  statut: StatutOperation
  statut_libelle: string
  rejet: string | null
  retiree: boolean
  motif_retrait: string
}

export interface SessionDetail extends Session {
  participants: Participant[]
  /** How many enrolments wait for the reader. */
  a_valider: number
}

export interface SessionSaisie {
  formation: number | null
  organisme: number | null
  a_distance: boolean
  ville: string
  pays: string
  date_debut: string | null
  date_fin: string | null
  heures: number | null
  cout: string | null
  devise: 'USD' | 'CDF'
  taux: string | null
  places: number | null
}

export const ETAT_SEVERITE: Record<EtatSession, string> = {
  prevue: 'info',
  en_cours: 'success',
  terminee: 'secondary',
  annulee: 'danger',
}

const SESSIONS = '/api/formation/sessions/'
const geste = <T>(id: number, nom: string, body: object = {}) =>
  request<T>(`${SESSIONS}${id}/${nom}/`, { method: 'POST', body })

export const fetchSessions = (annee: number) => request<Session[]>(`${SESSIONS}?annee=${annee}`)
export const fetchSession = (id: number) => request<SessionDetail>(`${SESSIONS}${id}/`)
export const enregistrerSession = (id: number | null, body: SessionSaisie) =>
  request<SessionDetail>(id === null ? SESSIONS : `${SESSIONS}${id}/`, {
    method: id === null ? 'POST' : 'PATCH',
    body,
  })
export const inscrireAgents = (id: number, agents: number[]) =>
  geste<SessionDetail>(id, 'inscrire', { agents })
export const validerInscriptions = (id: number) => geste<SessionDetail>(id, 'valider')
export const annulerSession = (id: number, motif: string) =>
  geste<SessionDetail>(id, 'annuler', { motif })
export const retirerInscription = (id: number, motif: string) =>
  request<void>(`/api/formation/inscriptions/${id}/retirer/`, { method: 'POST', body: { motif } })
