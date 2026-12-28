import { fetchFichier, request } from '@/shared/utils/http'

export type Lecture = 'service' | 'sexe' | 'categorie' | 'formation'

/** A group of agents, or a training: who was trained, for how long, at what cost in USD. */
export interface RangFormation {
  cle: string
  nom: string
  /** The agents in service at the end of the year, or today; 0 for a training. */
  effectif: number
  /** Those of them who were trained, in percent. */
  part: number | null
  agents: number
  participations: number
  heures: number
  cout: string
}

export interface Statistiques {
  annee: number
  jour: string
  total: RangFormation
  lectures: Record<Lecture, RangFormation[]>
  /** The attendances not entered yet, the sessions without a cost, the cost of those without
   * anyone. */
  a_saisir: number
  sans_cout: number
  sans_participant: string
}

export const LECTURES: { value: Lecture; label: string }[] = [
  { value: 'service', label: 'Service' },
  { value: 'sexe', label: 'Sexe' },
  { value: 'categorie', label: 'Catégorie' },
  { value: 'formation', label: 'Formation' },
]

const STATISTIQUES = '/api/formation/statistiques/'
export const fetchStatistiques = (annee: number) =>
  request<Statistiques>(`${STATISTIQUES}?annee=${annee}`)
export const fetchStatistiquesExcel = (annee: number) =>
  fetchFichier(`${STATISTIQUES}excel/?annee=${annee}`)
