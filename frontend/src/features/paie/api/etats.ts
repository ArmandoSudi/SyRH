import { fetchFichier, request, type Fichier } from '@/shared/utils/http'

// The registers and the returns of a month (registers and returns D15).

export interface DocumentPaie {
  code: string
  libelle: string
  /** A return to a body, not a register. */
  declaration: boolean
  /** Dressed for one bank at a time: what was withheld for its loans (bank loan deductions D13). */
  par_banque: boolean
}

export interface MoisEtats {
  mois: string
  provisoire: boolean
}

export interface ListeEtats {
  etats: DocumentPaie[]
  /** The months with figures, the latest first. */
  mois: MoisEtats[]
}

export interface ColonneEtat {
  libelle: string
  genre: 'texte' | 'nombre' | 'montant' | 'taux'
}

export interface RangEtat {
  genre: 'titre' | 'ligne' | 'sous_total' | 'total'
  /** One for a title; else one per column. An amount is a string, as « 12.50 » or in words. */
  valeurs: (string | number | null)[]
}

export interface TableauEtat {
  titre: string
  colonnes: ColonneEtat[]
  rangs: RangEtat[]
}

export interface EtatPaie {
  code: string
  /** For a document by bank, the banks whose loans the month withheld; the first is shown. */
  banques: { id: number; libelle: string }[]
  libelle: string
  mois: string
  provisoire: boolean
  avis: string[]
  tableaux: TableauEtat[]
}

const BASE = '/api/paie/etats/'

export function fetchEtats(): Promise<ListeEtats> {
  return request<ListeEtats>(BASE)
}

function parametres(mois: string, banque: number | null): URLSearchParams {
  return new URLSearchParams(banque === null ? { mois } : { mois, banque: String(banque) })
}

export function fetchEtat(code: string, mois: string, banque: number | null = null) {
  return request<EtatPaie>(`${BASE}${code}/?${parametres(mois, banque)}`)
}

export function fetchEtatFichier(
  code: string,
  mois: string,
  format: 'pdf' | 'excel',
  banque: number | null = null,
): Promise<Fichier> {
  return fetchFichier(`${BASE}${code}/${format}/?${parametres(mois, banque)}`)
}

/** The rows of a search: the whole of a group whose title matches, else its matching lines under
 * their title. The totals would not be theirs, so they are left out. */
export function chercher(rangs: RangEtat[], texte: string, normalise: (t: string) => string) {
  const voulu = normalise(texte.trim())
  if (!voulu) return rangs
  const contient = (rang: RangEtat) =>
    normalise(rang.valeurs.filter((v) => typeof v === 'string').join(' ')).includes(voulu)
  const gardes: RangEtat[] = []
  let titre: RangEtat | null = null
  let entier = false
  for (const rang of rangs) {
    if (rang.genre === 'titre') {
      entier = contient(rang)
      titre = entier ? null : rang
      if (entier) gardes.push(rang)
    } else if (rang.genre !== 'total' && entier) {
      gardes.push(rang)
    } else if (rang.genre === 'ligne' && contient(rang)) {
      if (titre) gardes.push(titre)
      titre = null
      gardes.push(rang)
    }
  }
  return gardes
}
