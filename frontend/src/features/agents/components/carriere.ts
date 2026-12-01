import { ouvertLe } from '@/features/agents/components/engagement'
import type { Categorie, Echelon, Grade } from '@/features/referentiels/api/referentiels'

/** The grid the classification dialog reads, fetched once with every row. */
export interface Grille {
  categories: Categorie[]
  grades: Grade[]
  echelons: Echelon[]
}

/** Where an échelon stands: catégorie rank, grade rank, échelon number (promotions D3),
 * or null when its grade or catégorie is unknown. */
export function rang(grille: Grille, echelonId: number): [number, number, number] | null {
  const echelon = grille.echelons.find((e) => e.id === echelonId)
  const grade = echelon && grille.grades.find((g) => g.id === echelon.grade)
  const categorie = grade && grille.categories.find((c) => c.id === grade.categorie)
  if (!echelon || !grade || !categorie) return null
  return [categorie.rang, grade.rang, echelon.numero]
}

function plusHaut(a: [number, number, number], b: [number, number, number]): boolean {
  for (let i = 0; i < 3; i++) {
    if (a[i] !== b[i]) return a[i]! > b[i]!
  }
  return false
}

/** The échelons open on a day and above the previous one (promotions D3, D14), in grid
 * order. Without a previous row, every open échelon. */
export function echelonsOfferts(
  grille: Grille,
  precedentEchelon: number | null,
  jour: string,
): Echelon[] {
  const base = precedentEchelon === null ? null : rang(grille, precedentEchelon)
  return grille.echelons.filter((e) => {
    if (!ouvertLe(e, jour)) return false
    if (base === null) return true
    const r = rang(grille, e.id)
    return r !== null && plusHaut(r, base)
  })
}

/** The grades of the offered échelons, in grid order. */
export function gradesOfferts(grille: Grille, echelons: Echelon[]): Grade[] {
  const ids = new Set(echelons.map((e) => e.grade))
  return grille.grades.filter((g) => ids.has(g.id))
}

/** A row of a career history: its kind and operation are all the helpers read. */
interface LigneCarriere {
  genre: string | null
  operation: { statut: string } | null
}

/** The row a new change follows: the latest one that is not rejected (promotions D3,
 * transfers D5). */
export function dernierClassement<T extends LigneCarriere>(rows: T[]): T | null {
  return rows.find((r) => r.operation?.statut !== 'rejetee') ?? null
}

/** A change still in progress blocks a new one (promotions D7, transfers D6). */
export function changementEnCours<T extends LigneCarriere>(rows: T[]): T | null {
  return (
    rows.find(
      (r) =>
        r.genre !== null &&
        !!r.operation &&
        ['brouillon', 'soumise', 'a_approuver'].includes(r.operation.statut),
    ) ?? null
  )
}
