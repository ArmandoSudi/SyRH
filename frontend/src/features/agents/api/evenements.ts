import type { StatutOperation } from '@/features/validations/api/validations'
import { request } from '@/shared/utils/http'

/** A document as an event lists it, with the link that attaches it (documents on events D21). */
export interface PieceEvenement {
  id: number
  lien: number | null
  nom_original: string
  type_document_code: string
  type_mime: string
}

/** A required piece of an event, satisfied or missing. */
export interface PieceExigee {
  code: string
  nom: string
  obligatoire: boolean
  satisfaite: boolean
  /** The documents the user may read. */
  documents: PieceEvenement[]
  /** Attached documents the user may not read (confidential). */
  confidentielles: number
}

export type ModeleEvenement =
  | 'contrat'
  | 'affectation'
  | 'classement'
  | 'conjoint'
  | 'enfant'
  | 'findependance'
  | 'interim'
  | 'suspension'
  | 'reprise'
  | 'sortie'
  | 'sanction'
  | 'distinction'
  | 'absence'

/** What an event records (agent summary page D6). */
export interface DetailsEvenement {
  id: number
  // contrat
  type_code?: string
  type_nom?: string
  date_debut?: string
  date_fin?: string | null
  fin_periode_essai?: string | null
  // affectation
  unite_code?: string
  unite_nom?: string
  fonction_nom?: string
  // classement
  grade_code?: string
  grade_nom?: string
  echelon_numero?: number
  categorie_code?: string
  reference_decision?: string
  date_decision?: string | null
  // conjoint (wife D5)
  nom?: string
  postnom?: string
  prenom?: string
  date_mariage?: string
  // enfant (children D6)
  sexe?: 'M' | 'F'
  date_naissance?: string
  // findependance (end of dependant status D15)
  motif?: string
  motif_libelle?: string
  dependant?: string
  lien?: string
  // interim (interims D9); also unite_code, fonction_nom, date_debut, date_fin
  fonction_code?: string
  titulaire_nom?: string | null
  titulaire_matricule?: string | null
  // suspension and reprise (suspensions D12); also date_debut, date_fin, reference_decision
  renouvelle?: number | null
  date_reprise?: string
  suspension_debut?: string
  // sortie (exit D15); also reference_decision, date_decision
  motif_nom?: string
  date_sortie?: string
  // sanction and distinction (sanctions and distinctions D15); also type_nom, motif,
  // date_fin, reference_decision, date_decision
  date_effet?: string
  taux_retenue?: number | null
  mois_retenue?: number | null
  montant?: number | null
  // absence (absences D1); also type_nom, date_debut, date_fin, motif
  date_fin_reelle?: string | null
  duree?: number
  statut_libelle?: string
}

/** The operation an event belongs to; null for rows entered before the workflow
 * (validation workflow D19). */
export interface OperationEvenement {
  id: number
  type_operation: string
  statut: StatutOperation
  statut_libelle: string
  /** The user who entered it, the only one who submits it. */
  auteur: number | null
  dernier_motif: string | null
}

/** One event of an agent with its pieces and status (documents on events D21). */
export interface EvenementEtat {
  cle: string
  modele: ModeleEvenement
  id: number
  /** The event kind; null when the row belongs to the hiring. */
  evenement: string | null
  evenement_libelle: string
  /** YYYY-MM-DD. */
  date: string
  libelle: string
  details: DetailsEvenement
  complet: boolean
  manquantes: string[]
  pieces: PieceExigee[]
  autres: PieceEvenement[]
  autres_confidentielles: number
  operation: OperationEvenement | null
}

function base(agentId: number): string {
  return `/api/agents/${agentId}/evenements/`
}

/** The agent's events, newest first, with their required pieces. */
export function listEvenements(agentId: number): Promise<EvenementEtat[]> {
  return request<EvenementEtat[]>(base(agentId))
}

/** Attaches one of the agent's documents to an event; returns the event's new status. */
export function attachDocument(
  agentId: number,
  evenement: Pick<EvenementEtat, 'modele' | 'id'>,
  documentId: number,
): Promise<EvenementEtat> {
  return request<EvenementEtat>(`${base(agentId)}${evenement.modele}/${evenement.id}/pieces/`, {
    method: 'POST',
    body: { document: documentId },
  })
}

/** Removes a link; the document stays in the file (D4). */
export function detachDocument(
  agentId: number,
  evenement: Pick<EvenementEtat, 'modele' | 'id'>,
  lien: number,
): Promise<EvenementEtat> {
  return request<EvenementEtat>(
    `${base(agentId)}${evenement.modele}/${evenement.id}/pieces/${lien}/retrait/`,
    { method: 'POST' },
  )
}
