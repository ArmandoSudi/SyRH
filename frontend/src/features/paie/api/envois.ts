import { request } from '@/shared/utils/http'

/** The payslips of an approved month by email (payslips by email D6, D13). Never an address. */

export type IssueEnvoi = 'envoye' | 'sans_adresse' | 'decede' | 'echec'

export interface LotEnvoi {
  statut: 'en_attente' | 'en_cours' | 'termine'
  statut_libelle: string
  lance_par: string | null
  lance_le: string
  debut: string | null
  fin: string | null
  envoyes: number
  sans_adresse: number
  decedes: number
  echecs: number
  erreur: string
}

export interface LigneEnvoi {
  bulletin: number
  matricule: string
  nom: string
  unite: string
  /** null while it was never sent. */
  issue: IssueEnvoi | null
  issue_libelle: string
  le: string | null
  /** The server's answer to a failure. */
  erreur: string
  tentatives: number
}

export interface EnvoisPossibles {
  envoyable: true
  blocage: ''
  en_cours: boolean
  /** The latest sending. */
  lot: LotEnvoi | null
  totaux: Record<IssueEnvoi | 'a_envoyer', number>
  /** What a sending would do now, for its confirmation. */
  previsions: { partiront: number; sans_adresse: number; decedes: number }
  agents: LigneEnvoi[]
}

export type Envois = EnvoisPossibles | { envoyable: false; blocage: string }

const url = (periode: number) => `/api/paie/periodes/${periode}/envois/`

export function fetchEnvois(periode: number): Promise<Envois> {
  return request<Envois>(url(periode))
}

export function envoyerBulletins(periode: number): Promise<Envois> {
  return request<Envois>(url(periode), { method: 'POST' })
}
