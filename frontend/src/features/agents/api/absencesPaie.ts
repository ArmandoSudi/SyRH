import type { StatutAbsence } from '@/features/agents/api/absences'
import type { Tranches } from '@/features/agents/api/heuresSup'
import type { EffetPaie } from '@/features/referentiels/api/referentiels'
import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** The effects that change pay, in the order of the columns (days of absence for pay D2). */
export type EffetCompte = Exclude<EffetPaie, 'remuneree'>
export const EFFETS: { cle: EffetCompte; libelle: string }[] = [
  { cle: 'non_remuneree', libelle: 'Non rémunérée' },
  { cle: 'retenue_salaire', libelle: 'Retenue sur salaire' },
  { cle: 'transport_retenu', libelle: 'Transport non versé' },
]

/** An agent's days of absence in a month (D7); signed in a correction (D12). */
export interface LignePaie {
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string | null
  /** YYYY-MM, the month concerned. */
  mois: string
  jours: Record<EffetCompte, number>
  calendaires: number
  absences: { type_nom: string; du: string; au: string; effet_paie_libelle: string }[]
}

export interface AbsenceEnAttente {
  id: number
  agent: number
  agent_nom: string
  type_nom: string
  date_debut: string
  fin_effective: string
  statut: StatutAbsence
  statut_libelle: string
}

/** An agent's overtime in a month, in minutes (overtime D15); signed in a correction. */
export interface LigneHeures {
  agent: number
  matricule: string
  agent_nom: string
  unite_nom: string | null
  /** YYYY-MM, the month concerned. */
  mois: string
  tranches: Tranches
  minutes: number
}

export interface HeuresEnAttente {
  id: number
  agent: number
  agent_nom: string
  date: string
  /** The minutes that fall in the month. */
  minutes: number
  statut: StatutAbsence
  statut_libelle: string
}

export interface Releve {
  id: number
  operation: number
  statut: StatutOperation
  statut_libelle: string
  auteur: string | null
  date_soumission: string | null
  motif_rejet: string | null
}

export interface MoisPaie {
  /** YYYY-MM. */
  mois: string
  debut: string
  fin: string
  /** The days of a full month (D6). */
  base: number
  /** Whether the figures are those of the statement, or today's count. */
  fige: boolean
  releve: Releve | null
  peut_soumettre: boolean
  /** Why the month cannot be submitted now; empty when it can. */
  blocage: string
  lignes: LignePaie[]
  corrections: LignePaie[]
  en_attente: AbsenceEnAttente[]
  heures: LigneHeures[]
  corrections_heures: LigneHeures[]
  heures_en_attente: HeuresEnAttente[]
}

/** The month's days of absence for pay, this month by default. */
export function fetchAbsencesPaie(mois?: string | null, unite?: number | null): Promise<MoisPaie> {
  const params = new URLSearchParams()
  if (mois) params.set('mois', mois)
  if (unite) params.set('unite', String(unite))
  const query = params.toString()
  return request<MoisPaie>(`/api/agents/absences/paie/${query ? `?${query}` : ''}`)
}

/** Submits the month for the whole ARPTC (D7, D20). */
export function soumettreReleve(mois: string): Promise<MoisPaie> {
  return request<MoisPaie>('/api/agents/absences/paie/soumettre/', {
    method: 'POST',
    body: { mois },
  })
}

/** The « Saisie du mois » grid of a service (D14, D15). */
export interface GrilleMois {
  mois: string
  jours_feries: { date: string; nom: string }[]
  types: { id: number; nom: string; effet_paie_libelle: string; avec_validation: boolean }[]
  /** The month's statement is submitted: what is added comes as a correction (D18). */
  releve_soumis: boolean
  agents: {
    id: number
    matricule: string
    nom: string
    absences: {
      id: number
      type_nom: string
      date_debut: string
      fin_effective: string
      statut: StatutAbsence
    }[]
  }[]
}

export interface LigneSaisie {
  agent: number
  /** YYYY-MM-DD. */
  jours: string[]
}

/** Why an agent's days were refused; nothing was saved (D17). */
export interface RefusSaisie {
  agent: number
  nom: string
  erreurs: string[]
}

export function fetchGrilleMois(mois: string | null, unite: number): Promise<GrilleMois> {
  const params = new URLSearchParams({ unite: String(unite) })
  if (mois) params.set('mois', mois)
  return request<GrilleMois>(`/api/agents/absences/saisie/?${params}`)
}

/** Saves and submits one absence per run of days; the answer is their number. */
export function saisirMois(
  mois: string,
  type: number,
  lignes: LigneSaisie[],
): Promise<{ absences: number }> {
  return request('/api/agents/absences/saisie/', { method: 'POST', body: { mois, type, lignes } })
}
