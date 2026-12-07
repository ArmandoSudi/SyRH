import type { StatutAbsence } from '@/features/agents/api/absences'
import type { RefusSaisie } from '@/features/agents/api/absencesPaie'
import type { OperationEvenement } from '@/features/agents/api/evenements'
import type { TrancheHeures } from '@/features/referentiels/api/referentiels'
import { TRANCHES } from '@/features/referentiels/components/tranches'
import { request, upload } from '@/shared/utils/http'

/** The minutes of each band (overtime D1). */
export type Tranches = Record<TrancheHeures, number>

/** An agent's overtime on one occasion (overtime D6 to D10). */
export interface HeuresSup {
  id: number
  agent: number
  matricule: string
  agent_nom: string
  /** The agent's unit that day; on the page only. */
  unite_nom?: string | null
  /** YYYY-MM-DD, the day the work starts. */
  date: string
  /** HH:MM. */
  heure_debut: string
  heure_fin: string
  /** The work ends on the next day. */
  lendemain: boolean
  minutes: number
  tranches: Tranches
  travail: string
  date_autorisation: string | null
  autorise_par: string
  /** Null without a document, or when the reader may not read its type (D18). */
  document: { id: number; nom: string; retire: boolean } | null
  statut: StatutAbsence
  statut_libelle: string
  date_annulation: string | null
  motif_annulation: string
  annule_par_nom: string | null
  operation: OperationEvenement | null
}

/** The fiche's card (D14): the entries and the current month's minutes. */
export interface HeuresFiche {
  mois: string
  validees: number
  en_attente: number
  /** In hours; null without a ceiling. */
  plafond: number | null
  heures: HeuresSup[]
}

export interface HeuresSaisie {
  date: string | null
  heure_debut: string | null
  heure_fin: string | null
  travail: string
  date_autorisation: string | null
  autorise_par: string
  fichier: File | null
}

export interface FiltresHeures {
  q?: string
  /** YYYY-MM. */
  mois?: string
  unite?: number
  statut?: StatutAbsence
  page?: number
  taille?: number
}

export interface PageHeures {
  count: number
  next: string | null
  previous: string | null
  results: HeuresSup[]
}

export interface ApercuHeures {
  minutes: number
  lendemain: boolean
  tranches: Tranches
  /** The agents who pass the monthly ceiling, with the reason (D11). */
  au_dela: { agent: number; nom: string; motif: string }[]
}

export type { RefusSaisie }

const LISTE = '/api/agents/heures-sup/'
const fiche = (agentId: number) => `/api/agents/${agentId}/heures-sup/`

function formulaire(data: HeuresSaisie): FormData {
  const form = new FormData()
  for (const [nom, valeur] of Object.entries(data)) {
    if (valeur instanceof File) form.append(nom, valeur, valeur.name)
    else if (valeur !== null) form.append(nom, valeur as string)
  }
  return form
}

export function fetchHeures(filtres: FiltresHeures = {}): Promise<PageHeures> {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(filtres)) {
    if (value !== undefined && value !== null && value !== '') params.set(key, String(value))
  }
  const query = params.toString()
  return request<PageHeures>(`${LISTE}${query ? `?${query}` : ''}`)
}

export function fetchHeuresAgent(agentId: number): Promise<HeuresFiche> {
  return request<HeuresFiche>(fiche(agentId))
}

/** Saves and submits the same work for several agents, or nothing (D13). */
export function saisirHeures(agents: number[], data: HeuresSaisie): Promise<{ heures: number }> {
  const form = formulaire(data)
  for (const agent of agents) form.append('agents', String(agent))
  return upload(LISTE, form)
}

/** Corrects a draft or rejected entry; without a file, its document stays (D10). */
export function corrigerHeures(
  agentId: number,
  id: number,
  data: HeuresSaisie,
): Promise<HeuresSup> {
  return upload(`${fiche(agentId)}${id}/`, formulaire(data), undefined, 'PATCH')
}

export function annulerHeures(
  agentId: number,
  id: number,
  motif_annulation: string,
): Promise<HeuresSup> {
  return request<HeuresSup>(`${fiche(agentId)}${id}/annulation/`, {
    method: 'POST',
    body: { motif_annulation },
  })
}

/** The split and the ceiling before saving; `heures` is the entry being corrected. */
export function fetchApercuHeures(data: {
  date: string
  heure_debut: string
  heure_fin: string
  agents: number[]
  heures?: number | null
}): Promise<ApercuHeures> {
  return request<ApercuHeures>(`${LISTE}apercu/`, { method: 'POST', body: data })
}

/** « 7 h », « 7 h 30 », « −1 h 15 ». */
export function formatMinutes(minutes: number): string {
  const total = Math.abs(minutes)
  const reste = total % 60
  const texte = `${Math.floor(total / 60)}\u00a0h${reste ? `\u00a0${String(reste).padStart(2, '0')}` : ''}`
  return minutes < 0 ? `−${texte}` : texte
}

/** « Jour ouvrable 1 h · Nuit 2 h 15 »: the bands with time, in order. */
export function repartition(tranches: Tranches): string {
  return TRANCHES.filter((t) => tranches[t.tranche])
    .map((t) => `${t.libelle} ${formatMinutes(tranches[t.tranche])}`)
    .join(' · ')
}

/** « 22:00 → 02:00 (lendemain) ». */
export function horaire(h: Pick<HeuresSup, 'heure_debut' | 'heure_fin' | 'lendemain'>): string {
  return `${h.heure_debut} → ${h.heure_fin}${h.lendemain ? ' (lendemain)' : ''}`
}
