import { request } from '@/shared/utils/http'

/** The monthly attendance report (attendance report D1 to D11), computed at each call. */
export interface JoursPresence {
  attendus: number
  presents: number
  /** Days in training: neither present nor absent. */
  formation: number
  /** Absent days per absence type id. */
  absents: Record<string, number>
  /** The absenteeism rate in percent; null without expected days. */
  taux: number | null
}

export interface AgentPresence extends JoursPresence {
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string | null
}

export interface ServicePresence extends JoursPresence {
  /** Null for « Sans service ». */
  unite: number | null
  code: string
  nom: string
  niveau: number
  agents: number
}

export interface EtatPresence {
  /** YYYY-MM. */
  mois: string
  debut: string
  /** The last day counted: today in the current month. */
  fin: string
  complet: boolean
  unite_nom: string | null
  /** The types with days in the month; `compte`: in the absenteeism rate. */
  types: { id: number; nom: string; compte: boolean }[]
  total: JoursPresence
  agents: AgentPresence[]
  services: ServicePresence[]
  /** Absences of the period not validated yet, so not counted. */
  en_attente: number
}

const BASE = '/api/agents/presences/'

function query(mois: string | null, unite: number | null): string {
  const params = new URLSearchParams()
  if (mois) params.set('mois', mois)
  if (unite) params.set('unite', String(unite))
  return params.size ? `?${params}` : ''
}

export function fetchPresences(mois: string | null, unite: number | null): Promise<EtatPresence> {
  return request<EtatPresence>(`${BASE}${query(mois, unite)}`)
}

/** The Excel file of the same figures (D14), a plain link: the session cookie goes with it. */
export function exportPresencesUrl(mois: string | null, unite: number | null): string {
  return `${BASE}export/${query(mois, unite)}`
}

/** « 9,5 % », or a dash without expected days. */
export function formatTaux(taux: number | null): string {
  return taux === null ? '—' : `${taux.toFixed(1).replace('.', ',')} %`
}
