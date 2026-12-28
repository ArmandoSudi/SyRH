import type { Decision, StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** The states of a month of pay (pay period D2). */
export type EtatPeriode = 'ouverte' | 'en_cours' | 'cloturee'

/** The totals saved with a closing (payroll run D23). */
export interface ChiffresPaie {
  agents: number
  total_brut: string
  total_retenues: string
  net: string
}

export interface PeriodePaie {
  id: number
  /** YYYY-MM. */
  mois: string
  etat: EtatPeriode
  etat_libelle: string
  demarree_le: string | null
  demarree_par: string | null
  /** The current closing request, rejected or not. */
  cloture: {
    statut: StatutOperation
    statut_libelle: string
    auteur: string | null
    date_soumission: string | null
  } | null
  cloturee_le: string | null
  /** Why its work cannot start, or its closing be submitted, now; "" when it can. */
  blocage_demarrage: string
  blocage_cloture: string
  /** The closing waits for the month's statement for pay only (variable items D26). */
  releve_manquant: boolean
  /** The year's school bonus is paid with this month. */
  prime_scolarite: boolean
  /** The official payroll pays the month (parallel run D4). */
  en_double: boolean
  /** Of those months, whether its figures are still to import (parallel run D3). */
  officiel_manquant: boolean
  /** null while the month has no saved figures that count: not submitted, rejected, or closed before
   * they were saved. */
  chiffres: ChiffresPaie | null
}

export interface PeriodePaieDetail extends PeriodePaie {
  /** Every step of the circuit, oldest first, the rejected submissions' included. */
  decisions: Decision[]
}

const BASE = '/api/paie/periodes/'

/** The months of pay, newest first. */
export function fetchPeriodes(): Promise<PeriodePaie[]> {
  return request<PeriodePaie[]>(BASE)
}

export function fetchPeriode(id: number): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(`${BASE}${id}/`)
}

export function ouvrirPeriode(mois: string): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(BASE, { method: 'POST', body: { mois } })
}

export function demarrerPeriode(id: number): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(`${BASE}${id}/demarrer/`, { method: 'POST' })
}

export function soumettreCloture(id: number): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(`${BASE}${id}/soumettre/`, { method: 'POST' })
}

/** Pays the year's school bonus with the month; refused when another month has it. */
export function verserScolarite(id: number): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(`${BASE}${id}/scolarite/`, { method: 'POST' })
}

export function retirerScolarite(id: number): Promise<PeriodePaieDetail> {
  return request<PeriodePaieDetail>(`${BASE}${id}/scolarite/`, { method: 'DELETE' })
}
