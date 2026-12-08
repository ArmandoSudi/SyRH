import type { EngagementFiche, Journalier } from '@/features/journaliers/api/journaliers'

export function engagement(changes: Partial<EngagementFiche> = {}): EngagementFiche {
  return {
    id: 5,
    journalier: 3,
    journalier_nom: 'Mabiala Joël',
    unite: 9,
    unite_nom: 'Service logistique',
    tache: 'Jardins',
    date_debut: '2026-11-02',
    date_fin: '2026-12-31',
    fin: '2026-12-31',
    statut: 'en_cours',
    statut_libelle: 'En cours',
    date_annulation: null,
    motif_annulation: '',
    annule_par_nom: null,
    operation: {
      id: 50,
      type_operation: 'journalier',
      statut: 'validee',
      statut_libelle: 'Validée',
      auteur: 1,
      dernier_motif: null,
    },
    changements: [],
    ...changes,
  }
}

export function journalier(changes: Partial<Journalier> = {}): Journalier {
  return {
    id: 3,
    nom_complet: 'Mabiala Joël',
    nom: 'Mabiala',
    postnom: '',
    prenom: 'Joël',
    sexe: 'M',
    date_naissance: '1990-03-02',
    lieu_naissance: 'Boma',
    nationalite: 'Congolaise',
    agent: null,
    identite_fixe: true,
    engagements: [engagement()],
    ...changes,
  }
}
