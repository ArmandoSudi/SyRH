import type { TypeMime } from '@/features/agents/api/documents'
import type { OperationEvenement } from '@/features/agents/api/evenements'

/** What the registers of interns and day labourers share; the names of their routes,
 * permissions and API start with it. */
export type Registre = 'stagiaire' | 'journalier'

/** The status of an internship or engagement, computed on the day (interns D8). */
export type StatutPeriode =
  'brouillon' | 'soumis' | 'rejete' | 'a_venir' | 'en_cours' | 'termine' | 'annule'

export const STATUTS_PERIODE: { value: StatutPeriode; label: string }[] = [
  { value: 'brouillon', label: 'Brouillon' },
  { value: 'soumis', label: 'Soumis' },
  { value: 'rejete', label: 'Rejeté' },
  { value: 'a_venir', label: 'À venir' },
  { value: 'en_cours', label: 'En cours' },
  { value: 'termine', label: 'Terminé' },
  { value: 'annule', label: 'Annulé' },
]

export function statutPeriodeSeverity(statut: StatutPeriode): string {
  switch (statut) {
    case 'en_cours':
      return 'success'
    case 'soumis':
    case 'a_venir':
      return 'info'
    case 'rejete':
      return 'danger'
    default:
      return 'secondary'
  }
}

/** The dates of an internship or engagement. */
export interface Periode {
  id: number
  /** YYYY-MM-DD, as first entered. */
  date_debut: string
  date_fin: string
  /** The actual last day, changes validated since included (D6). */
  fin: string
  statut: StatutPeriode
  statut_libelle: string
  date_annulation: string | null
  motif_annulation: string
  annule_par_nom: string | null
  operation: OperationEvenement | null
}

/** A new last day with its reason (D6). */
export interface Changement {
  id: number
  date_fin: string
  motif: string
  auteur_nom: string | null
  date_creation: string
  operation: OperationEvenement | null
}

export interface PeriodeFiche extends Periode {
  changements: Changement[]
}

export interface DocumentPersonne {
  id: number
  titre: string
  nom_original: string
  type_mime: TypeMime
  taille: number
  date_creation: string
  cree_par_nom: string | null
  retire: boolean
  motif_retrait: string
  date_retrait: string | null
  retire_par_nom: string | null
}

export interface Identite {
  nom: string
  postnom: string
  prenom: string
  sexe: 'M' | 'F' | ''
  date_naissance: string | null
  lieu_naissance: string
  nationalite: string
  telephone: string
  courriel: string
}

/** A person's page; the keys a profile may not read are absent. */
export interface Personne extends Omit<Identite, 'telephone' | 'courriel'> {
  id: number
  nom_complet: string
  telephone?: string
  courriel?: string
  /** Hired since (D17). */
  agent: { id: number; matricule: string } | null
  /** Only the chef and the Direction RH still correct the identity (D5). */
  identite_fixe: boolean
  documents?: DocumentPersonne[]
}

/** Someone already registered with this name and birth date (D4). */
export interface Doublon {
  id: number
  nom: string
  date_naissance: string
  lieu_naissance: string
}

/** A new last day, as typed (D6). */
export interface NouvelleFin {
  date_fin: string | null
  motif: string
}

/** What fills in « Engager un agent » (D17). */
export interface Reprise extends Identite {
  id: number
  nom_complet: string
  date_naissance: string
  /** The day the contract must follow. */
  dernier_jour: string | null
}

/** A change of last day awaits its validation. */
export const enAttente = (periode: PeriodeFiche) =>
  periode.changements.some(
    (c) => c.operation && ['soumise', 'a_approuver'].includes(c.operation.statut),
  )
export const estValide = (periode: Periode) =>
  ['a_venir', 'en_cours', 'termine'].includes(periode.statut)

/** « 150,50 USD ». */
export function formatUsd(montant: string | number): string {
  const texte = Number(montant).toLocaleString('fr-FR', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })
  return `${texte} USD`
}
