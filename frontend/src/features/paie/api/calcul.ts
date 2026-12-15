import type { EtatPeriode } from '@/features/paie/api/periodes'
import { request } from '@/shared/utils/http'

/** An agent's month (base salary D11). Amounts are decimal strings in USD, null when
 * `problemes` says what is missing. */
export interface LigneCalcul {
  agent: number
  matricule: string
  agent_nom: string
  /** On the last day in service. */
  grade: string | null
  jours_dus: number
  /** Days of unpaid absence, deducted. */
  jours_absence: number
  /** Days of sickness or maternity, whose transport is not paid (transport D6). */
  jours_sans_transport: number
  salaire_base: string | null
  prime_anciennete: string | null
  /** Base salary and seniority bonus, before deductions and without transport (bonus D7). */
  total_brut: string | null
  logement: string | null
  /** What is paid, without the days of sickness and maternity. */
  transport: string | null
  transport_retenu: string | null
  retenue: string | null
  prestation: string | null
  problemes: string[]
}

export interface Calcul {
  /** YYYY-MM. */
  mois: string
  etat: EtatPeriode
  agents: LigneCalcul[]
  /** How many agents have a problem: they are left out of the totals. */
  problemes: number
  total: {
    salaire_base: string
    prime_anciennete: string
    total_brut: string
    logement: string
    transport: string
    transport_retenu: string
    retenue: string
    prestation: string
  }
}

/** Days in service in a row with the same amounts (D4). */
export interface PeriodeCalcul {
  du: string
  au: string
  grades: string[]
  salaire_mensuel: string
  /** Per completed year of seniority; zero without one. */
  anciennete_annuelle: string
  logement_mensuel: string
  transport_mensuel: string
  jours_service: number
  jours_dus: number
  jours_absence: number
  jours_sans_transport: number
  salaire_base: string
  prime_anciennete: string
  logement: string
  transport: string
  transport_retenu: string
  retenue: string
}

export interface CalculAgent extends LigneCalcul {
  /** The days of pay of a full month. */
  base: number
  /** Completed years of seniority on the first of the month. */
  annees: number
  jours_service: number
  periodes: PeriodeCalcul[]
  absences: {
    type_nom: string
    effet_paie: string
    effet: string
    du: string
    au: string
    jours: number
  }[]
}

const BASE = '/api/paie/calcul/'

/** Every agent's month, computed at the call and stored nowhere. */
export function fetchCalcul(mois: string): Promise<Calcul> {
  return request<Calcul>(`${BASE}?mois=${mois}`)
}

export function fetchCalculAgent(agent: number, mois: string): Promise<CalculAgent> {
  return request<CalculAgent>(`${BASE}${agent}/?mois=${mois}`)
}

const format = new Intl.NumberFormat('fr-FR', {
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

/** An amount with its two decimals, so that columns line up; a dash when there is none. */
export const montant = (valeur: string | null) =>
  valeur === null ? '—' : format.format(Number(valeur))
