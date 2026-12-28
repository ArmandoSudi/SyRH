import { fetchFichier, request } from '@/shared/utils/http'

export type Nature = 'texte' | 'choix' | 'date' | 'nombre'
export type Operateur = 'contient' | 'parmi' | 'sauf' | 'entre' | 'vide' | 'rempli'

export interface Colonne {
  cle: string
  libelle: string
  nature: Nature
}
export interface Source {
  cle: string
  libelle: string
  /** Read over a period, otherwise on a day. */
  periode: boolean
  colonnes: Colonne[]
}
export interface Filtre {
  colonne: string
  operateur: Operateur
  /** A text, the values chosen, or two bounds (« 2026-01-31 », 12), either one absent. */
  valeur: string | (string | number | null)[] | null
}
export interface Tri {
  colonne: string
  decroissant: boolean
}
export interface Definition {
  source: string
  colonnes: string[]
  filtres: Filtre[]
  tris: Tri[]
}
export interface Quand {
  jour: string
  du: string
  au: string
}
export interface Apercu {
  total: number
  colonnes: Colonne[]
  lignes: string[][]
}
export interface Standard {
  cle: string
  nom: string
  definition: Definition
}
export interface ListeEnregistree {
  id: number
  nom: string
  definition: Definition
  partagee: boolean
  mienne: boolean
  auteur: string | null
}

const BASE = '/api/listes/'

export const fetchSources = () =>
  request<{ sources: Source[]; standards: Standard[] }>(`${BASE}sources/`)
export const fetchListes = () => request<ListeEnregistree[]>(BASE)
export const fetchValeurs = (source: string, colonne: string, quand: Quand) =>
  request<string[]>(`${BASE}valeurs/?${new URLSearchParams({ source, colonne, ...quand })}`)
export const fetchApercu = (definition: Definition, quand: Quand) =>
  request<Apercu>(`${BASE}apercu/`, { method: 'POST', body: { definition, ...quand } })
export function exporterListe(
  format: 'excel' | 'pdf',
  titre: string,
  definition: Definition,
  quand: Quand,
) {
  const form = new FormData()
  form.append('demande', JSON.stringify({ format, titre, definition, ...quand }))
  return fetchFichier(`${BASE}export/`, form)
}
export const enregistrerListe = (
  id: number | null,
  body: { nom: string; partagee: boolean; definition: Definition },
) =>
  request<ListeEnregistree>(id === null ? BASE : `${BASE}${id}/`, {
    method: id === null ? 'POST' : 'PATCH',
    body,
  })
export const retirerListe = (id: number) =>
  request(`${BASE}${id}/retirer/`, { method: 'POST', body: {} })

export const OPERATEURS: Record<Nature, { value: Operateur; label: string }[]> = (() => {
  const vides = [
    { value: 'vide' as const, label: 'est vide' },
    { value: 'rempli' as const, label: "n'est pas vide" },
  ]
  const entre = { value: 'entre' as const, label: 'est entre' }
  return {
    texte: [{ value: 'contient', label: 'contient' }, ...vides],
    choix: [{ value: 'parmi', label: 'est' }, { value: 'sauf', label: "n'est pas" }, ...vides],
    date: [entre, ...vides],
    nombre: [entre, ...vides],
  }
})()

/** A filter still being typed is not sent. */
export function complet({ colonne, operateur, valeur }: Filtre): boolean {
  if (!colonne) return false
  if (operateur === 'vide' || operateur === 'rempli') return true
  if (Array.isArray(valeur)) {
    return operateur === 'entre' ? valeur.some((v) => v !== null) : valeur.length > 0
  }
  return Boolean(valeur?.trim())
}
