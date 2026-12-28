import type { EtatPeriode } from '@/features/paie/api/periodes'
import type { StatutOperation } from '@/features/validations/api/validations'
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
  /** The gains added by Rémunération: per grade, a rate or typed (typed items D1). */
  autres_gains: string | null
  /** The gains above, before deductions and without transport (bonus D7, family D10). */
  total_brut: string | null
  logement: string | null
  /** What is paid, without the days of sickness and maternity. */
  transport: string | null
  transport_retenu: string | null
  /** The benefits added by Rémunération, outside the gross total. */
  autres_avantages: string | null
  retenue: string | null
  prestation: string | null
  /** No CNSS number yet on the first of the month: the agent's share is zero (deductions D3). */
  cnss_en_attente: boolean
  /** Decided by a sanction, which Rémunération does not read (variable items D20). */
  retenue_decision: string | null
  /** The added deductions, per grade or typed: an advance. The rates are in `retenues`. */
  autres_retenues: string | null
  /** The CNSS of the months paid while the affiliation was pending (payroll run D18). */
  rattrapage_cnss: string | null
  /** What the closed months add to the net pay or take from it (retroactive adjustments D18);
   * absent from what was saved before phase 6.14, like the other fields of the adjustments. */
  total_rappels?: string | null
  /** What an earlier adjustment left to withhold; negative when this pay postpones it. */
  retenue_trop_percu?: string | null
  /** The instalments of the loans and advances; absent before phase 6.15. */
  retenue_prets?: string | null
  /** What the final settlement adds, or takes; absent before phase 6.16. */
  total_decompte?: string | null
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

/** The CNSS of a past month, at the base and the rate saved then (payroll run D17). */
export interface RattrapageCNSS {
  /** YYYY-MM. */
  mois: string
  libelle: string
  base: string
  taux: string
  montant: string
}

export interface CauseRappel {
  code: string
  libelle: string
  detail: string
  /** No validated event explains it: the control report asks for a justification. */
  anomalie: boolean
}

/** What this pay settles of a closed month, item by item (retroactive adjustments D3). */
export interface Rappel {
  /** YYYY-MM. */
  mois: string
  /** On the net pay. */
  net: string
  lignes: {
    code: string
    libelle: string
    nature: string
    /** Signed: a deduction withheld in excess is negative. */
    montant: string
    base: string | null
    taux: string | null
    /** The CNSS of a month whose affiliation is still pending. */
    en_attente: boolean
  }[]
  causes: CauseRappel[]
}

/** What the adjustments left the agent owing (D10, D11). */
export interface TropPercu {
  avant: string
  repris: string
  reporte: string
  reste: string
}

/** An agent the month does not pay, due an amount or owing one (D6). */
export interface RappelSansPaie {
  agent: number
  matricule: string
  agent_nom: string
  /** YYYY-MM. */
  mois: string[]
  net: string
  problemes: string[]
}

/** What SyRH finds for a month the official payroll paid, and does not pay (parallel run D20). */
export interface RappelDouble {
  agent: number
  matricule: string
  agent_nom: string
  /** YYYY-MM. */
  mois: string
  /** null when the month cannot be computed. */
  net: string | null
  problemes: string[]
}

/** A line of an item added by Rémunération (typed items D28): the days and the monthly amount of a
 * grade, the base and the rate, or what was typed. The fields its mode does not use are null. */
export interface ElementCalcul extends TotalRubrique {
  nature: string
  du: string | null
  au: string | null
  jours: number | null
  mensuel: string | null
  base: string | null
  taux: string | null
  quantite: string | null
  taux_unitaire: string | null
  /** The reason of an entry, else "". */
  motif: string
  /** A line of the final settlement: `quantite` is then the days of leave. */
  decompte?: boolean
}

/** Where the month's absences and overtime come from (variable items D1, D2, D5): its validated
 * statement, today's records, or today's records of a month that will never have a statement. */
export type SourceCalcul = 'valide' | 'provisoire' | 'anterieur'

export interface Calcul {
  /** YYYY-MM. */
  mois: string
  etat: EtatPeriode
  /** The closing that saved these figures (payroll run D21); null when they are computed at the
   * call. */
  enregistre: { le: string; statut: StatutOperation; statut_libelle: string } | null
  /** The year's school bonus is paid with this month. */
  scolarite: boolean
  source: SourceCalcul
  /** How many agents have corrections of earlier months in the statement. */
  corrections: number
  /** How many agents have an adjustment. */
  rappels?: number
  rappels_sans_paie?: RappelSansPaie[]
  rappels_double_paie?: RappelDouble[]
  /** How many final settlements the month pays. */
  decomptes?: number
  /** Overtime of agents with no day in service in the month, which it does not pay. */
  heures_sans_service: { agent: number; matricule: string; agent_nom: string; minutes: number }[]
  /** The entries of agents with no day in service in the month, which it does not pay. */
  saisies_sans_service: {
    agent: number
    matricule: string
    agent_nom: string
    rubrique: string
    montant: string
  }[]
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
    autres_gains: string
    total_brut: string
    logement: string
    transport: string
    transport_retenu: string
    autres_avantages: string
    retenue: string
    prestation: string
    retenue_decision: string
    autres_retenues: string
    rattrapage_cnss: string
    total_rappels?: string
    retenue_trop_percu?: string
    retenue_prets?: string
    total_decompte?: string
    total_retenues: string
    net: string
  }
  affiliations_en_attente: number
  /** In the order of the items; the absence is in `total.retenue`. */
  retenues: TotalRubrique[]
  patronales: TotalRubrique[]
  /** The added items, but the rates among the deductions and the employer shares. */
  elements: (TotalRubrique & { nature: string })[]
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

/** A loan in the agent's month, withheld or not (advances and loans D17). */
export interface PretCalcul {
  pret: number
  libelle: string
  /** What was lent. */
  total: string
  /** The instalment. */
  du: string
  /** What this pay withholds: less than `du` when `reduite`, zero when `suspendu`. */
  montant: string
  reste: string
  suspendu: boolean
  reduite: boolean
  /** Withheld in full with the final settlement. */
  solde?: boolean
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
  /** In the order of the items. */
  elements: ElementCalcul[]
  /** Withheld with this pay, oldest first. */
  rattrapages: RattrapageCNSS[]
  /** Those that do not fit in this net pay and wait for the next (payroll run D19). */
  rattrapages_reportes: RattrapageCNSS[]
  /** Oldest month first. */
  rappels?: Rappel[]
  trop_percu?: TropPercu | null
  prets?: PretCalcul[]
  /** The final settlement this month pays: its lines are in `elements`. */
  decompte?: { decompte: number; sortie: string; reste_du: string | null } | null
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

/** Every agent's month: what its closing saved, or else computed at the call. */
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
export const montant = (valeur: string | number | null) =>
  valeur === null ? '—' : format.format(Number(valeur))

/** « +158,20 », « −87,90 ». */
export const signe = (valeur: string | number) => {
  const n = Number(valeur)
  return `${n > 0 ? '+' : n < 0 ? '−' : ''}${montant(String(Math.abs(n)))}`
}
