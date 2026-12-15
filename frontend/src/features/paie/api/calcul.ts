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
  prime_interim: string | null
  heures_sup: string | null
  /** Family allowances (family D4). */
  allocations: string | null
  /** Zero outside its month (family D7). */
  prime_scolarite: string | null
  /** The gains above, before deductions and without transport (bonus D7, family D10). */
  total_brut: string | null
  logement: string | null
  /** What is paid, without the days of sickness and maternity. */
  transport: string | null
  transport_retenu: string | null
  retenue: string | null
  prestation: string | null
  /** No CNSS number yet on the first of the month: the agent's share is zero (deductions D3). */
  cnss_en_attente: boolean
  /** Decided by a sanction, which Rémunération does not read (variable items D20). */
  retenue_decision: string | null
  /** The absence, the CNSS, the IPR and the other deductions (deductions D12). */
  total_retenues: string | null
  net: string | null
  problemes: string[]
}

/** The month's total of a pay item; null for an employer share whose rate is not entered. */
export interface TotalRubrique {
  code: string
  libelle: string
  montant: string | null
}

/** What an item takes from the agent, or costs the ARPTC (deductions D6 to D11). */
export interface Cotisation extends TotalRubrique {
  base: string
  taux: string | null
  /** The CNSS of an agent whose affiliation is pending. */
  en_attente: boolean
}

/** Where the month's absences and overtime come from (variable items D1, D2, D5): its validated
 * statement, today's records, or today's records of a month that will never have a statement. */
export type SourceCalcul = 'valide' | 'provisoire' | 'anterieur'

export interface Calcul {
  /** YYYY-MM. */
  mois: string
  etat: EtatPeriode
  /** The year's school bonus is paid with this month. */
  scolarite: boolean
  source: SourceCalcul
  /** How many agents have corrections of earlier months in the statement: shown, not paid. */
  corrections: number
  /** Overtime of agents with no day in service in the month, which it does not pay. */
  heures_sans_service: { agent: number; matricule: string; agent_nom: string; minutes: number }[]
  agents: LigneCalcul[]
  /** How many agents have a problem: they are left out of the totals. */
  problemes: number
  total: {
    salaire_base: string
    prime_anciennete: string
    prime_interim: string
    heures_sup: string
    allocations: string
    prime_scolarite: string
    total_brut: string
    logement: string
    transport: string
    transport_retenu: string
    retenue: string
    prestation: string
    retenue_decision: string
    total_retenues: string
    net: string
  }
  affiliations_en_attente: number
  /** In the order of the items; the absence is in `total.retenue`. */
  retenues: TotalRubrique[]
  patronales: TotalRubrique[]
}

/** Days in service in a row with the same amounts (D4). */
export interface PeriodeCalcul {
  du: string
  au: string
  grades: string[]
  salaire_mensuel: string
  /** Per completed year of seniority; zero without one. */
  anciennete_annuelle: string
  /** Per child and for the wife; zeros without a dependant. */
  montant_enfant: string
  montant_epouse: string
  famille_mensuelle: string
  logement_mensuel: string
  transport_mensuel: string
  jours_service: number
  jours_dus: number
  jours_absence: number
  jours_sans_transport: number
  salaire_base: string
  prime_anciennete: string
  allocations: string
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
  /** The dependants counted for the month, and on which day (family D1). */
  famille: { au: string; enfants: number; epouse: boolean }
  /** The children paid for, the amount per child and the grade it comes from; null outside the
   * month of the school bonus. */
  scolarite: { enfants: number; montant: string; grade: string | null } | null
  /** "" while the affiliation is pending. */
  numero_cnss: string
  /** The base salary less the unpaid absence (deductions D4). */
  base_cotisations: string | null
  retenues: Cotisation[]
  patronales: Cotisation[]
  source: SourceCalcul
  /** In USD with four decimals; null without overtime. */
  taux_horaire: string | null
  /** The overtime by band; `majoration` is the percentage added to the hourly rate. */
  heures: { tranche: string; minutes: number; majoration: number; montant: string }[]
  /** The days of interim with the same monthly amount. */
  interims: { du: string; au: string; mensuel: string; jours: number; montant: string }[]
  /** `reduite`: brought down so that the net pay stays above zero. */
  decisions: {
    du: string
    au: string
    taux: number
    jours: number
    montant: string
    reduite: boolean
  }[]
  /** What the statement changes to earlier months, plus or minus. */
  corrections: {
    mois: string
    jours: { effet: string; jours: number }[]
    heures: { tranche: string; minutes: number }[]
  }[]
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
