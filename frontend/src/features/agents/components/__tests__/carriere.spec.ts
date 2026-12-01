import { describe, expect, it } from 'vitest'

import type { ClassementHistorique } from '@/features/agents/api/classements'
import type { Categorie, Echelon, Grade } from '@/features/referentiels/api/referentiels'

import {
  changementEnCours,
  dernierClassement,
  echelonsOfferts,
  gradesOfferts,
  rang,
  type Grille,
} from '../carriere'

const periode = { date_ouverture: '2015-01-01', date_fermeture: null }
const categories = [
  { id: 1, code: 'B', nom: 'Maîtrise', rang: 1, ...periode },
  { id: 2, code: 'A', nom: 'Cadres', rang: 2, ...periode },
] as Categorie[]
const grades = [
  { id: 10, categorie: 1, code: 'B1', nom: 'Agent', rang: 9, ...periode },
  { id: 20, categorie: 2, code: 'A2', nom: 'Attaché', rang: 1, ...periode },
  { id: 21, categorie: 2, code: 'A1', nom: 'Attaché principal', rang: 2, ...periode },
] as Grade[]
const echelons = [
  { id: 100, grade: 10, numero: 5, libelle: 'B1 — Échelon 5', ...periode },
  { id: 200, grade: 20, numero: 1, libelle: 'A2 — Échelon 1', ...periode },
  { id: 201, grade: 20, numero: 2, libelle: 'A2 — Échelon 2', ...periode },
  { id: 210, grade: 21, numero: 1, libelle: 'A1 — Échelon 1', ...periode },
  {
    id: 211,
    grade: 21,
    numero: 2,
    libelle: 'A1 — Échelon 2',
    date_ouverture: '2025-01-01',
    date_fermeture: null,
  },
] as Echelon[]
const grille: Grille = { categories, grades, echelons }

function row(id: number, genre: ClassementHistorique['genre'], statut?: string) {
  return {
    id,
    genre,
    grade_code: 'A2',
    echelon_numero: 2,
    operation: statut ? { statut } : null,
  } as unknown as ClassementHistorique
}

describe('carriere', () => {
  it('ranks by catégorie, grade then échelon (promotions D3)', () => {
    expect(rang(grille, 100)).toEqual([1, 9, 5])
    expect(rang(grille, 210)).toEqual([2, 2, 1])
    expect(rang(grille, 999)).toBeNull()
  })

  it('offers only higher échelons open on the day', () => {
    const offerts = echelonsOfferts(grille, 200, '2024-06-01')
    expect(offerts.map((e) => e.id)).toEqual([201, 210])
    expect(echelonsOfferts(grille, 200, '2025-06-01').map((e) => e.id)).toEqual([201, 210, 211])
    expect(gradesOfferts(grille, offerts).map((g) => g.code)).toEqual(['A2', 'A1'])
    expect(echelonsOfferts(grille, null, '2024-06-01')).toHaveLength(4)
  })

  it('finds the row a change follows and a change in progress', () => {
    const rows = [row(3, 'promotion', 'rejetee'), row(2, 'avancement', 'soumise'), row(1, null)]
    expect(dernierClassement(rows)?.id).toBe(2)
    expect(changementEnCours(rows)?.id).toBe(2)
    expect(changementEnCours([row(3, 'promotion', 'validee'), row(1, null)])).toBeNull()
  })
})
