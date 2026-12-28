import { request } from '@/shared/utils/http'

/** An operation's status in the workflow (validation workflow D7). */
export type StatutOperation = 'brouillon' | 'soumise' | 'a_approuver' | 'validee' | 'rejetee'

export type Boite = 'a_valider' | 'mes_saisies' | 'suivi'

interface CompteBancaire {
  banque_code: string
  banque_nom: string
  numero: string
  date_effet: string
}

/** A bank account entered, with the one it replaces (bank transfer D7). */
export interface CompteOperation extends CompteBancaire {
  remplace: CompteBancaire | null
}

/** A loan to validate, or the change of one (advances and loans D19). */
export interface PretOperation {
  /** The loan, whose letter a bank's loan has (bank loan deductions D19). */
  pret: number
  nature_libelle: string
  banque_libelle: string | null
  cause: 'changement_banque' | 'deces' | null
  cause_libelle: string | null
  reference: string
  courrier: string | null
  montant: string
  mensualite: string
  /** YYYY-MM-DD, its first day. */
  premier_mois: string
  nombre_mois: number
  motif: string
  reste: string
  dernier_net: { net: string; mois: string } | null
  changement: {
    genre_libelle: string
    premier_mois: string | null
    nombre_mois: number | null
    montant: string | null
    recu_le: string | null
    motif: string
  } | null
}

/** A final settlement to validate (final settlement D20). */
export interface DecompteOperation {
  jours_conge: number
  solde_conge: number | null
  motif_conge: string
  lignes: { rubrique: number; libelle: string; nature: string; montant: string; motif: string }[]
  sortie: string
  dernier_net: { net: string; mois: string } | null
}

/** An emergency's care voucher to validate (care vouchers D20). */
export interface BonOperation {
  id: number
  numero: string
  beneficiaire: string
  lien_libelle: string
  prestataire: string
  type_soin: string
  date_soins: string
  motif: string
}

/** A provider's invoice to validate (dispute statement D9). */
export interface FactureOperation {
  id: number
  numero: string
  prestataire: string
  /** YYYY-MM. */
  mois: string
  devise: string
  lignes: number
  total_annonce: string
  a_payer: string
  conteste: string
}

/** Somebody to exclude from medical cover (exclusions D3). */
export interface ExclusionOperation {
  personne: string
  date_debut: string
  date_fin: string | null
  motif: string
}

/** An agent enrolled in a training (training sessions D6). */
export interface InscriptionOperation {
  session: number
  formation: string
  organisme: string
  lieu: string
  date_debut: string
  date_fin: string
}

/** A year's training plan, in USD (training plan D5). */
export interface PlanOperation {
  annee: number
  numero: number
  formations: number
  budget: string
  /** The budget it would replace. */
  budget_en_vigueur: string | null
}

/** One operation on the Validations page (D18, D20). */
export interface Operation {
  id: number
  type_operation: string
  type_libelle: string
  statut: StatutOperation
  statut_libelle: string
  /** Null for a statement, about a month (YYYY-MM), for an internship and for a day labourer. */
  agent: { id: number; matricule: string; nom: string } | null
  mois: string | null
  stagiaire: { id: number; nom: string } | null
  journalier: { id: number; nom: string } | null
  /** Null for the other kinds, and for who does not open Paie. */
  compte?: CompteOperation | null
  pret?: PretOperation | null
  decompte?: DecompteOperation | null
  /** Null too for who may not read about care. */
  bon?: BonOperation | null
  facture?: FactureOperation | null
  exclusion?: ExclusionOperation | null
  inscription?: InscriptionOperation | null
  /** Null for who does not open Formation. */
  plan?: PlanOperation | null
  auteur: { id: number; nom: string } | null
  /** Where it waits: the superior's validation or the directeur's approval. */
  etape: 'validation' | 'approbation' | null
  /** The author's unit, where the operation was entered. */
  unite: { id: number; code: string; nom: string } | null
  approbation_requise: boolean
  /** Why the Direction RH approves outside the type's rule, such as leave beyond the balance. */
  motif_approbation: string
  date_creation: string
  date_soumission: string | null
  /** Days since the last step, while pending. */
  jours_attente: number | null
  dernier_motif: string | null
  /** What still blocks it, such as missing pieces. */
  problemes: string[]
  peut_decider: boolean
  peut_soumettre: boolean
}

export interface Decision {
  id: number
  etape: string
  etape_libelle: string
  resultat: string
  resultat_libelle: string
  motif: string
  approbation_incluse: boolean
  auteur: string | null
  date_creation: string
}

export interface OperationDetail extends Operation {
  decisions: Decision[]
}

/** Whether a kind of operation also needs the Direction RH's approval (D9). */
export interface RegleApprobation {
  id: number
  type_operation: string
  type_libelle: string
  approbation_direction_rh: boolean
  date_modification: string
}

const BASE = '/api/validations/'

export function listOperations(boite: Boite): Promise<Operation[]> {
  return request<Operation[]>(`${BASE}?boite=${boite}`)
}

export function fetchOperation(id: number): Promise<OperationDetail> {
  return request<OperationDetail>(`${BASE}${id}/`)
}

export function fetchCompteur(): Promise<{ a_valider: number }> {
  return request<{ a_valider: number }>(`${BASE}compteur/`)
}

export function soumettre(id: number): Promise<Operation> {
  return request<Operation>(`${BASE}${id}/soumettre/`, { method: 'POST' })
}

export function valider(id: number): Promise<Operation> {
  return request<Operation>(`${BASE}${id}/valider/`, { method: 'POST' })
}

export function rejeter(id: number, motif: string): Promise<Operation> {
  return request<Operation>(`${BASE}${id}/rejeter/`, { method: 'POST', body: { motif } })
}

export function listRegles(): Promise<RegleApprobation[]> {
  return request<RegleApprobation[]>(`${BASE}regles/`)
}

export function changerRegle(id: number, approbation: boolean): Promise<RegleApprobation> {
  return request<RegleApprobation>(`${BASE}regles/${id}/`, {
    method: 'PATCH',
    body: { approbation_direction_rh: approbation },
  })
}
