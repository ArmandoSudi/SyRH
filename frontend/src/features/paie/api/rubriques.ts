import type { Bareme, GenreBareme } from '@/features/paie/api/baremes'
import { request } from '@/shared/utils/http'

/** What can appear on a payslip and how SyRH computes it (pay items D2 to D7). */
export interface RubriquePaie {
  id: number
  code: string
  libelle: string
  libelle_en: string
  nature: string
  mode_calcul: string
  /** '' unless the mode is « Calculé par SyRH ». */
  role: string
  /** '' unless the mode is « Taux × base ». */
  base: string
  imposable: boolean
  cotisable: boolean
  ordre: number
  /** The body it is declared to, '' for none (registers and returns D8). */
  organisme: string
  date_ouverture: string
  date_fermeture: string | null
  /** The kind of scale the item takes, '' for none (pay scales D2). */
  genre_bareme: '' | GenreBareme
  /** Its version in force today, null when none (pay scales D10). */
  bareme_en_vigueur: Bareme | null
}

type Choix = { value: string; label: string }[]

/** The natures in their payslip order, as the API words them (D3). */
export const NATURES: Choix = [
  { value: 'gain', label: 'Gain' },
  { value: 'retenue', label: 'Retenue' },
  { value: 'avantage_legal', label: 'Avantage légal' },
  { value: 'cotisation_patronale', label: 'Cotisation patronale' },
]

export const MODES_CALCUL: Choix = [
  { value: 'bareme_grade', label: 'Barème par grade' },
  { value: 'taux_base', label: 'Taux × base' },
  { value: 'quantite_taux', label: 'Quantité × taux' },
  { value: 'montant_saisi', label: 'Montant saisi' },
  { value: 'calcule', label: 'Calculé par SyRH' },
]

export const BASES: Choix = [
  { value: 'salaire_base', label: 'Salaire de base' },
  { value: 'brut', label: 'Total brut' },
]

export const ROLES: Choix = [
  { value: 'salaire_base', label: 'Salaire de base' },
  { value: 'transport', label: 'Transport' },
  { value: 'logement', label: 'Logement' },
  { value: 'anciennete', label: "Prime d'ancienneté" },
  { value: 'allocations_familiales', label: 'Allocations familiales' },
  { value: 'prime_scolarite', label: 'Prime de scolarité' },
  { value: 'interim', label: "Prime d'intérim" },
  { value: 'heures_sup', label: 'Heures supplémentaires' },
  { value: 'absence', label: 'Retenue pour absence' },
  { value: 'decision', label: 'Retenue sur décision' },
  { value: 'cnss', label: 'CNSS' },
  { value: 'ipr', label: 'IPR' },
  { value: 'pret', label: 'Remboursement de prêt' },
  { value: 'pret_bancaire', label: 'Retenue pour prêt bancaire' },
  { value: 'trop_percu', label: 'Trop-perçu' },
  { value: 'avance', label: "Remboursement d'avance" },
  { value: 'conge', label: 'Indemnité de congé non pris' },
]

export const ORGANISMES: Choix = [
  { value: 'cnss', label: 'CNSS' },
  { value: 'dgi', label: 'DGI' },
  { value: 'inpp', label: 'INPP' },
  { value: 'onem', label: 'ONEM' },
]

export function libelleDe(choix: Choix, value: string): string {
  return choix.find((c) => c.value === value)?.label ?? value
}

export interface RubriquesOptions {
  date?: string
  toutes?: boolean
  nature?: string
}

/** The items open on a date (the API defaults to today), or all, in payslip order (D10). */
export function fetchRubriques(options: RubriquesOptions = {}): Promise<RubriquePaie[]> {
  const search = new URLSearchParams()
  if (options.date) search.set('date', options.date)
  if (options.toutes) search.set('toutes', '1')
  if (options.nature) search.set('nature', options.nature)
  const text = search.toString()
  return request<RubriquePaie[]>(`/api/paie/rubriques/${text ? `?${text}` : ''}`)
}
