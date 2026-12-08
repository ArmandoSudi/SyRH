import type { StageFiche, Stagiaire } from '@/features/stagiaires/api/stagiaires'

export function stage(changes: Partial<StageFiche> = {}): StageFiche {
  return {
    id: 5,
    stagiaire: 3,
    stagiaire_nom: 'Kalala Grâce',
    type: 1,
    type_nom: 'Stage académique',
    etablissement: 'Université de Kinshasa',
    filiere: 'Droit',
    unite: 9,
    unite_nom: 'Service juridique',
    encadreur: { id: 7, matricule: 'AR/0007/20', nom: 'Ilunga' },
    date_debut: '2026-11-02',
    date_fin: '2026-12-31',
    fin: '2026-12-31',
    statut: 'en_cours',
    statut_libelle: 'En cours',
    date_annulation: null,
    motif_annulation: '',
    annule_par_nom: null,
    numero_attestation: '',
    date_attestation: null,
    attestation_par_nom: null,
    operation: {
      id: 50,
      type_operation: 'stage',
      statut: 'validee',
      statut_libelle: 'Validée',
      auteur: 1,
      dernier_motif: null,
    },
    changements: [],
    ...changes,
  }
}

export function stagiaire(changes: Partial<Stagiaire> = {}): Stagiaire {
  return {
    id: 3,
    nom_complet: 'Kalala Grâce',
    nom: 'Kalala',
    postnom: '',
    prenom: 'Grâce',
    sexe: 'F',
    date_naissance: '2002-05-04',
    lieu_naissance: 'Kananga',
    nationalite: 'Congolaise',
    agent: null,
    identite_fixe: true,
    stages: [stage()],
    ...changes,
  }
}
