import { describe, expect, it } from 'vitest'

import type { EvenementEtat } from '@/features/agents/api/evenements'
import type { Unite } from '@/features/referentiels/api/referentiels'

import {
  detailAnciennete,
  cheminUnite,
  chronologie,
  detailEvenement,
  etatPieces,
  formatAge,
  formatAnciennete,
  nomComplet,
} from '../fiche'

function evenement(values: Partial<EvenementEtat>): EvenementEtat {
  return {
    cle: 'contrat-1',
    modele: 'contrat',
    id: 1,
    evenement: 'engagement',
    evenement_libelle: 'Engagement',
    date: '2020-03-01',
    libelle: '',
    details: { id: 1 },
    complet: true,
    manquantes: [],
    pieces: [],
    autres: [],
    autres_confidentielles: 0,
    operation: null,
    ...values,
  }
}

describe('formatAnciennete', () => {
  it('writes years and months with their plurals', () => {
    expect(formatAnciennete({ annees: 12, mois: 3, jours: 5 })).toBe('12 ans 3 mois')
    expect(formatAnciennete({ annees: 1, mois: 0, jours: 0 })).toBe('1 an')
    expect(formatAnciennete({ annees: 0, mois: 1, jours: 20 })).toBe('1 mois')
    expect(formatAnciennete({ annees: 2, mois: 11, jours: 0 })).toBe('2 ans 11 mois')
  })

  it('says less than a month, or a dash without seniority', () => {
    expect(formatAnciennete({ annees: 0, mois: 0, jours: 12 })).toBe("moins d'un mois")
    expect(formatAnciennete(null)).toBe('—')
  })
})

describe('small formatters', () => {
  it('formats age, names and pieces state', () => {
    expect(formatAge(1)).toBe('1 an')
    expect(formatAge(40)).toBe('40 ans')
    expect(nomComplet({ nom: 'Mukendi', postnom: '', prenom: 'Patrick' })).toBe('Mukendi Patrick')
    expect(etatPieces(0)).toBe('Complet')
    expect(etatPieces(1)).toBe('1 pièce manquante')
    expect(etatPieces(3)).toBe('3 pièces manquantes')
  })
})

describe('detailAnciennete', () => {
  const base = {
    annees: 5,
    mois: 0,
    jours: 0,
    jours_non_comptes: 0,
    date_reference: '2020-01-01',
    prochaine_annuite: '2026-01-01',
    suspendue: false,
  }
  it('says the days not counted, then the next annuité or that it is stopped', () => {
    expect(detailAnciennete(null)).toEqual([])
    expect(detailAnciennete(base)).toEqual(['Prochaine annuité le 01/01/2026'])
    expect(detailAnciennete({ ...base, jours_non_comptes: 1 })).toEqual([
      'dont 1 jour non compté',
      'Prochaine annuité le 01/01/2026',
    ])
    expect(
      detailAnciennete({
        ...base,
        jours_non_comptes: 40,
        prochaine_annuite: null,
        suspendue: true,
      }),
    ).toEqual(['dont 40 jours non comptés', 'Annuité suspendue'])
    expect(detailAnciennete({ ...base, prochaine_annuite: null })).toEqual([])
  })
})

describe('detailEvenement', () => {
  it('describes an exit (exit D15)', () => {
    const details = {
      id: 9,
      motif_nom: 'Retraite pour limite d’âge',
      date_sortie: '2026-11-30',
      reference_decision: 'DRT/2026/3',
      date_decision: '2026-10-01',
    }
    expect(detailEvenement(evenement({ modele: 'sortie', details }))).toBe(
      'Retraite pour limite d’âge, dernier jour de service le 30/11/2026 · décision DRT/2026/3 du 01/10/2026',
    )
  })

  it('describes a sanction and a distinction with their effect (sanctions and distinctions D15)', () => {
    const sanction = {
      id: 3,
      type_nom: 'Mise à pied',
      date_effet: '2025-03-10',
      date_fin: '2025-03-24',
      taux_retenue: 100,
      mois_retenue: 1,
      motif: 'Absences',
      reference_decision: 'DEC/SAN/1',
      date_decision: '2025-03-01',
    }
    expect(detailEvenement(evenement({ modele: 'sanction', details: sanction }))).toBe(
      'Mise à pied · du 10/03/2025 au 24/03/2025 · retenue de 100 % pendant 1 mois · Absences · décision DEC/SAN/1 du 01/03/2025',
    )
    const prime = { id: 4, type_nom: 'Prime exceptionnelle', montant: 250000, motif: '' }
    expect(detailEvenement(evenement({ modele: 'distinction', details: prime }))).toBe(
      `Prime exceptionnelle · ${(250000).toLocaleString('fr-FR')} FC`,
    )
  })

  it('describes a suspension, a renewal and a reprise (suspensions D12)', () => {
    const details = {
      id: 3,
      type_nom: 'Mise en disponibilité',
      date_debut: '2024-01-01',
      date_fin: '2025-12-31',
      renouvelle: null,
      reference_decision: 'DEC/S/1',
      date_decision: '2023-12-15',
    }
    expect(detailEvenement(evenement({ modele: 'suspension', details }))).toBe(
      'Mise en disponibilité du 01/01/2024 au 31/12/2025 · décision DEC/S/1 du 15/12/2023',
    )
    const renewal = { ...details, renouvelle: 2, reference_decision: '' }
    expect(detailEvenement(evenement({ modele: 'suspension', details: renewal }))).toBe(
      'Mise en disponibilité (renouvellement) du 01/01/2024 au 31/12/2025',
    )
    const reprise = {
      id: 4,
      type_nom: 'Détachement',
      date_reprise: '2026-03-01',
      suspension_debut: '2025-01-01',
      reference_decision: '',
    }
    expect(detailEvenement(evenement({ modele: 'reprise', details: reprise }))).toBe(
      'Reprise le 01/03/2026, fin de la suspension (Détachement) commencée le 01/01/2025',
    )
  })

  it('describes an interim with its replaced holder or a vacant post (interims D9)', () => {
    const details = {
      id: 5,
      unite_code: 'BCAR',
      fonction_nom: 'Chef de bureau',
      titulaire_nom: 'Ilunga',
      titulaire_matricule: 'ARPTC/0013/2019',
      date_debut: '2026-03-01',
      date_fin: '2026-03-31',
      reference_decision: 'DEC/INT/1',
      date_decision: '2026-02-20',
    }
    expect(detailEvenement(evenement({ modele: 'interim', details }))).toBe(
      'Chef de bureau, BCAR — en remplacement de Ilunga (ARPTC/0013/2019), du 01/03/2026 au 31/03/2026 · décision DEC/INT/1 du 20/02/2026',
    )
    const vacant = { ...details, titulaire_nom: null, reference_decision: '' }
    expect(detailEvenement(evenement({ modele: 'interim', details: vacant }))).toBe(
      'Chef de bureau, BCAR — poste vacant, du 01/03/2026 au 31/03/2026',
    )
  })

  it('names a child with its sex (children D6)', () => {
    const details = { id: 3, nom: 'Mbuyi', postnom: '', prenom: 'Grâce', sexe: 'F' as const }
    expect(detailEvenement(evenement({ modele: 'enfant', details }))).toBe('Fille : Mbuyi Grâce')
    expect(
      detailEvenement(evenement({ modele: 'enfant', details: { ...details, sexe: 'M' } })),
    ).toBe('Fils : Mbuyi Grâce')
  })

  it('describes each kind of row', () => {
    const contrat = {
      id: 1,
      type_code: 'CDD',
      type_nom: 'Contrat à durée déterminée',
      date_debut: '2020-03-01',
      date_fin: '2021-02-28',
      fin_periode_essai: '2020-05-31',
    }
    expect(detailEvenement(evenement({ details: contrat }))).toBe(
      "Contrat à durée déterminée (CDD) du 01/03/2020 au 28/02/2021, essai jusqu'au 31/05/2020",
    )
    expect(
      detailEvenement(
        evenement({ details: { ...contrat, date_fin: null, fin_periode_essai: null } }),
      ),
    ).toBe('Contrat à durée déterminée (CDD) depuis le 01/03/2020')
    expect(
      detailEvenement(
        evenement({
          modele: 'affectation',
          details: {
            id: 2,
            unite_code: 'SCAR',
            unite_nom: 'Service carrière',
            fonction_nom: 'Juriste',
          },
        }),
      ),
    ).toBe('SCAR — Service carrière · Juriste')
    expect(
      detailEvenement(
        evenement({
          modele: 'classement',
          details: {
            id: 3,
            grade_code: 'A1',
            grade_nom: 'Attaché',
            echelon_numero: 2,
            categorie_code: 'A',
          },
        }),
      ),
    ).toBe('Grade A1 — Attaché, échelon 2 (catégorie A)')
  })
})

describe('chronologie', () => {
  it('groups the hiring rows with the Engagement and keeps the order', () => {
    const rows = [
      evenement({
        cle: 'classement-9',
        modele: 'classement',
        evenement: 'promotion',
        evenement_libelle: 'Promotion',
        date: '2023-01-01',
        manquantes: ['DEC'],
      }),
      evenement({
        cle: 'affectation-8',
        modele: 'affectation',
        evenement: 'mutation',
        evenement_libelle: 'Mutation',
        date: '2023-01-01',
      }),
      evenement({ cle: 'contrat-1', manquantes: ['CTR', 'CNI'] }),
      evenement({
        cle: 'affectation-2',
        modele: 'affectation',
        evenement: null,
        evenement_libelle: 'Engagement (inclus)',
      }),
      evenement({
        cle: 'classement-3',
        modele: 'classement',
        evenement: null,
        evenement_libelle: 'Engagement (inclus)',
      }),
    ]
    const etapes = chronologie(rows)
    expect(etapes.map((e) => [e.date, e.libelle, e.lignes.length, e.manquantes])).toEqual([
      ['2023-01-01', 'Promotion', 1, 1],
      ['2023-01-01', 'Mutation', 1, 0],
      ['2020-03-01', 'Engagement', 3, 2],
    ])
  })
})

describe('cheminUnite', () => {
  const unite = (id: number, code: string, parent: number | null) => ({ id, code, parent }) as Unite

  it('lists a unit and its parents from the top', () => {
    const unites = [unite(1, 'DG', null), unite(2, 'DRH', 1), unite(3, 'SCAR', 2)]
    expect(cheminUnite(unites, 3).map((u) => u.code)).toEqual(['DG', 'DRH', 'SCAR'])
    expect(cheminUnite(unites, 99)).toEqual([])
  })
})
