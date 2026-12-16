import { request } from '@/shared/utils/http'

/** An entry of the month (typed items D12): an amount, or a quantity and its unit rate. Decimals
 * are strings, in USD but for the quantity. */
export interface SaisiePaie {
  id: number
  agent: number
  matricule: string
  agent_nom: string
  rubrique: number
  rubrique_code: string
  rubrique_libelle: string
  nature: string
  mode_calcul: string
  montant: string | null
  quantite: string | null
  taux_unitaire: string | null
  motif: string
  /** What it pays or withholds. */
  total: string
}

/** An item that can be typed, open on the first of the month (D15). */
export interface RubriqueSaisie {
  id: number
  code: string
  libelle: string
  nature: string
  mode_calcul: string
}

export interface ElementsMois {
  /** YYYY-MM. */
  mois: string
  /** Why the month takes no change; "" when it does (D16). */
  blocage: string
  /** By agent name, then in the order of the items. */
  saisies: SaisiePaie[]
  totaux: { code: string; libelle: string; nature: string; saisies: number; montant: string }[]
  rubriques: RubriqueSaisie[]
}

/** The values of the item's mode; the others are null. */
export interface ValeursSaisie {
  montant: number | null
  quantite: number | null
  taux_unitaire: number | null
  motif: string
}

const BASE = '/api/paie/elements/'

export function fetchElements(mois: string): Promise<ElementsMois> {
  return request<ElementsMois>(`${BASE}?mois=${mois}`)
}

/** The same entry for every agent, all or none (D17). */
export function ajouterSaisie(
  data: ValeursSaisie & { mois: string; rubrique: number | null; agents: number[] },
): Promise<{ saisies: number }> {
  return request<{ saisies: number }>(BASE, { method: 'POST', body: data })
}

export function corrigerSaisie(id: number, data: ValeursSaisie): Promise<SaisiePaie> {
  return request<SaisiePaie>(`${BASE}${id}/`, { method: 'PATCH', body: data })
}

export function retirerSaisie(id: number): Promise<void> {
  return request<void>(`${BASE}${id}/`, { method: 'DELETE' })
}
