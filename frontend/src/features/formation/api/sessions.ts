import type { StatutOperation } from '@/features/validations/api/validations'
import { request, upload } from '@/shared/utils/http'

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
  /** The results still missing, once the session is over. */
  a_saisir: number
}

export type Presence = 'present' | 'partiel' | 'absent'
export type Resultat = 'reussite' | 'echec' | 'sans_evaluation'
export const PRESENCES: { value: Presence; label: string }[] = [
  { value: 'present', label: 'Présent' },
  { value: 'partiel', label: 'Présent en partie' },
  { value: 'absent', label: 'Absent' },
]
export const RESULTATS: { value: Resultat; label: string }[] = [
  { value: 'reussite', label: 'Réussite' },
  { value: 'echec', label: 'Échec' },
  { value: 'sans_evaluation', label: 'Sans évaluation' },
]
export const RESULTAT_SEVERITE: Record<Resultat, string> = {
  reussite: 'success',
  echec: 'danger',
  sans_evaluation: 'secondary',
}

/** What came of a training for an agent; empty until entered (training results). */
export interface Issue {
  presence: Presence | ''
  heures_suivies: number | null
  resultat: Resultat | ''
  certificat_intitule: string
  certificat: { id: number; nom: string } | null
}

export interface Participant extends Issue {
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
  /** The types of document a certificate may have. */
  types_certificat: { id: number; nom: string }[]
}

/** A training in the agent's record. */
export interface FormationSuivie extends Issue {
  id: number
  session: number
  formation: string
  organisme: string
  lieu: string
  date_debut: string
  date_fin: string
  etat: EtatSession
  heures: number | null
  presence_libelle: string
  resultat_libelle: string
}

export interface FormationsAgent {
  formations: FormationSuivie[]
  competences: string[]
}

export type LigneResultat = Pick<Issue, 'presence' | 'heures_suivies' | 'resultat'> & {
  id: number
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
export const enregistrerResultats = (id: number, lignes: LigneResultat[]) =>
  geste<SessionDetail>(id, 'resultats', { lignes })
export const fetchFormationsAgent = (agent: number) =>
  request<FormationsAgent>(`/api/formation/agents/${agent}/`)

/** The title of a certificate, and its file when it is new. */
export function joindreCertificat(
  id: number,
  intitule: string,
  fichier: File | null,
  type: number | null,
) {
  const form = new FormData()
  form.append('intitule', intitule)
  if (fichier) form.append('fichier', fichier, fichier.name)
  if (type !== null) form.append('type_document', String(type))
  return upload<void>(`/api/formation/inscriptions/${id}/certificat/`, form)
}

/** An agent in training, now or soon, for the page « Absences » (training and absences D6). */
export interface EnFormation {
  id: number
  agent: number
  agent_nom: string
  matricule: string
  unite: string | null
  formation: string
  lieu: string
  date_debut: string
  date_fin: string
  en_cours: boolean
}
export const fetchEnFormation = () => request<EnFormation[]>('/api/formation/en-cours/')
