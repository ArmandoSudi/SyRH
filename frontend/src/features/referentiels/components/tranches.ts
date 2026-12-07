import type { TrancheHeures } from '@/features/referentiels/api/referentiels'

/** The overtime bands in display order, as the backend declares them (TrancheHeures, D1). */
export const TRANCHES: { tranche: TrancheHeures; libelle: string; quand: string }[] = [
  { tranche: 'jour', libelle: 'Jour ouvrable', quand: 'Du lundi au samedi, hors de la nuit' },
  { tranche: 'nuit', libelle: 'Nuit', quand: 'La nuit, du lundi au samedi' },
  { tranche: 'repos', libelle: 'Repos hebdomadaire', quand: 'Le dimanche, jour et nuit' },
  { tranche: 'ferie', libelle: 'Jour férié', quand: 'Un jour férié, même un dimanche' },
]
