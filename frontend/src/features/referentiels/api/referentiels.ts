import { request } from '@/shared/utils/http'

export type TypeUnite = 'direction' | 'departement' | 'service' | 'bureau'

export interface SiteResume {
  id: number
  code: string
  nom: string
}

export interface Site extends SiteResume {
  ville: string
  siege: boolean
  /** First day the site is closed, YYYY-MM-DD. */
  date_fermeture: string | null
}

export interface Unite {
  id: number
  code: string
  nom: string
  type: TypeUnite
  type_libelle: string
  parent: number | null
  site: SiteResume
  date_ouverture: string
  /** First day the unit no longer exists, YYYY-MM-DD. */
  date_fermeture: string | null
}

/** A row of the grid, open from date_ouverture to date_fermeture excluded. */
interface Periode {
  id: number
  date_ouverture: string
  /** First day the row no longer exists, YYYY-MM-DD. */
  date_fermeture: string | null
}

export interface Categorie extends Periode {
  code: string
  nom: string
  /** A higher rank is a higher catégorie. */
  rang: number
}

export interface Grade extends Periode {
  categorie: number
  code: string
  nom: string
  /** Rank within the catégorie; a higher rank is a higher grade. */
  rang: number
}

export interface Echelon extends Periode {
  grade: number
  numero: number
  /** "A1 — Échelon 3" */
  libelle: string
}

export type Nature = 'responsabilite' | 'execution'

/** A job function, open from date_ouverture to date_fermeture excluded (fonctions D16). */
export interface Fonction extends Periode {
  code: string
  nom: string
  /** Responsabilité: the holder heads a unit or a team. */
  nature: Nature
  /** "Responsabilité" or "Exécution" */
  nature_libelle: string
  /** Level in the validation circuit, 4 directeur to 1 attaché de bureau (validation D1). */
  niveau_hierarchique: number | null
  niveau_hierarchique_libelle: string | null
}

/** A contract type and the rules phase 2.3 reads from it (contract types D17). */
export interface TypeContrat extends Periode {
  code: string
  nom: string
  /** A contract of this type must have an end date. */
  duree_determinee: boolean
  /** A contract of this type may have a probation period. */
  periode_essai: boolean
}

/** A kind of supporting document (document types D19). */
export interface TypeDocument extends Periode {
  code: string
  nom: string
  /** Read only by the groups below (document storage D13); edited in Django admin. */
  confidentiel: boolean
  groupes_autorises: number[]
  groupes_autorises_noms: string[]
}

/** Event kinds that rest on a document, in the order of the agent's life (document types D2). */
export type Evenement =
  | 'engagement'
  | 'renouvellement'
  | 'avancement'
  | 'promotion'
  | 'mutation'
  | 'detachement'
  | 'disponibilite'
  | 'reprise'
  | 'interim'
  | 'sanction'
  | 'distinction'
  | 'sortie'
  | 'absence'
  | 'mariage'
  | 'naissance'
  | 'fin_dependance'
  | 'formation'

/** A document type an event kind requires; type_document is the type's id. */
export interface PieceRequise extends Periode {
  evenement: Evenement
  evenement_libelle: string
  type_document: number
  obligatoire: boolean
}

/** A reason an agent leaves for good (exit reasons D19); type_document is the type's id. */
export interface MotifSortie extends Periode {
  code: string
  nom: string
  type_document: number
  type_document_libelle: string
  /** Counted in the retirement forecast and alerts. */
  retraite: boolean
  /** The exit goes to the heirs. */
  deces: boolean
  /** Who may leave for this reason (exit reasons 3.9, D1). */
  agents: boolean
  stagiaires: boolean
  consultants: boolean
}

/** A position that suspends a career without ending it (exit reasons D19). */
export interface TypeSuspension extends Periode {
  code: string
  nom: string
  /** Mise en disponibilité or détachement: the agent's event and status (suspensions D2). */
  evenement: 'disponibilite' | 'detachement'
  evenement_libelle: string
  type_document: number
  type_document_libelle: string
  compte_anciennete: boolean
  /** Longest single period; null when the decision sets it. */
  duree_max_mois: number | null
  /** Renewals allowed; null for no limit. */
  renouvellements_max: number | null
}

/** A disciplinary sanction type (sanctions and distinctions D1, D2). */
export interface TypeSanction extends Periode {
  code: string
  nom: string
  type_document: number
  type_document_libelle: string
  /** The sanction withholds part of the salary: a rate and a number of months. */
  retenue: boolean
  /** The sanction runs to an end date (a mise à pied). */
  datee: boolean
}

/** A distinction type (D1, D2). */
export interface TypeDistinction extends Periode {
  code: string
  nom: string
  type_document: number
  type_document_libelle: string
  /** The distinction comes with a one-off amount. */
  montant: boolean
}

/** What an absence does to pay (absence types D2); Milestone 6 applies it. */
export type EffetPaie = 'remuneree' | 'transport_retenu' | 'retenue_salaire' | 'non_remuneree'

/** A kind of absence or leave (absence types D1 to D6). */
export type NatureAbsence = 'ordinaire' | 'maladie' | 'maternite'

export interface TypeAbsence extends Periode {
  code: string
  nom: string
  effet_paie: EffetPaie
  effet_paie_libelle: string
  /** Maternity and sick leave follow rules of their own (maternity and sickness D1). */
  nature: NatureAbsence
  nature_libelle: string
  /** The piece an entry must carry; null when none. */
  type_document: number | null
  type_document_libelle: string | null
  /** Longest absence, with its unit; both null/"" when there is no limit. */
  duree_max: number | null
  unite_duree: '' | 'jours' | 'mois'
  /** The days come off the annual leave balance (phase 5.3). */
  compte_conge: boolean
  /** Entries go through the validation circuit (phase 5.2). */
  avec_validation: boolean
  /** The days count in the absenteeism rate (attendance report D6). */
  compte_absenteisme: boolean
}

/** A public holiday (annual leave D1): every year when annee is null, else that year only. */
export interface JourFerie extends Periode {
  nom: string
  jour: number
  mois: number
  mois_libelle: string
  annee: number | null
}

/** An overtime band (overtime D1). */
export type TrancheHeures = 'jour' | 'nuit' | 'repos' | 'ferie'

/** The dated percentage added to the hours of one band (overtime D3). */
export interface MajorationHeures extends Periode {
  tranche: TrancheHeures
  tranche_libelle: string
  taux: number
}

/** A kind of internship (interns D3). */
export interface TypeStage extends Periode {
  code: string
  nom: string
}

/** A bank agents are paid through (banks D17); swift is "" when unknown. */
export interface Banque extends Periode {
  code: string
  nom: string
  swift: string
}

/** The general parameters later phases read (general parameters D2). */
export type CleParametre =
  | 'age_limite_enfant'
  | 'enfants_max'
  | 'age_retraite'
  | 'duree_carriere'
  | 'taille_max_piece'
  | 'jours_conge_mois'
  | 'anciennete_conge'
  | 'maladies_repetees'
  | 'jours_base_paie'
  | 'heures_jour_paie'
  | 'nuit_debut'
  | 'nuit_fin'
  | 'plafond_heures_sup'
  | 'validite_bon'
  | 'seuil_facture'
  | 'quote_part_soins'

/** A dated value of one general parameter (general parameters D17). */
export interface Parametre extends Periode {
  cle: CleParametre
  cle_libelle: string
  unite: string
  valeur: number
}

export interface PeriodeOptions {
  date?: string
  toutes?: boolean
}

function query(params: Record<string, string | undefined>): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value) search.set(key, value)
  }
  const text = search.toString()
  return text ? `?${text}` : ''
}

/** Units open on a date (the API defaults to today), or every unit with toutes. */
export function fetchUnites(options: { date?: string; toutes?: boolean } = {}): Promise<Unite[]> {
  return request<Unite[]>(
    `/api/referentiels/unites/${query({ date: options.date, toutes: options.toutes ? '1' : undefined })}`,
  )
}

/** Open sites, or every site with toutes. */
export function fetchSites(options: { toutes?: boolean } = {}): Promise<Site[]> {
  return request<Site[]>(
    `/api/referentiels/sites/${query({ toutes: options.toutes ? '1' : undefined })}`,
  )
}

function periode(options: PeriodeOptions): string {
  return query({ date: options.date, toutes: options.toutes ? '1' : undefined })
}

/** Catégories open on a date (the API defaults to today), highest first, or all with toutes. */
export function fetchCategories(options: PeriodeOptions = {}): Promise<Categorie[]> {
  return request<Categorie[]>(`/api/referentiels/categories/${periode(options)}`)
}

/** Grades open on a date, in grid order, or all with toutes. */
export function fetchGrades(options: PeriodeOptions = {}): Promise<Grade[]> {
  return request<Grade[]>(`/api/referentiels/grades/${periode(options)}`)
}

/** Échelons open on a date, in grid order, or all with toutes. */
export function fetchEchelons(options: PeriodeOptions = {}): Promise<Echelon[]> {
  return request<Echelon[]>(`/api/referentiels/echelons/${periode(options)}`)
}

/** Fonctions open on a date, responsabilité first then by name, or all with toutes. */
export function fetchFonctions(options: PeriodeOptions = {}): Promise<Fonction[]> {
  return request<Fonction[]>(`/api/referentiels/fonctions/${periode(options)}`)
}

/** Contract types open on a date, by name, or all with toutes. */
export function fetchTypesContrat(options: PeriodeOptions = {}): Promise<TypeContrat[]> {
  return request<TypeContrat[]>(`/api/referentiels/types-contrat/${periode(options)}`)
}

/** Document types open on a date, by name, or all with toutes. */
export function fetchTypesDocument(options: PeriodeOptions = {}): Promise<TypeDocument[]> {
  return request<TypeDocument[]>(`/api/referentiels/types-document/${periode(options)}`)
}

/** Required documents open on a date, in event order, mandatory first, or all with toutes. */
export function fetchPiecesRequises(options: PeriodeOptions = {}): Promise<PieceRequise[]> {
  return request<PieceRequise[]>(`/api/referentiels/pieces-requises/${periode(options)}`)
}

/** Exit reasons open on a date (the API defaults to today), by name, or all with toutes. */
export function fetchMotifsSortie(options: PeriodeOptions = {}): Promise<MotifSortie[]> {
  return request<MotifSortie[]>(`/api/referentiels/motifs-sortie/${periode(options)}`)
}

/** Suspension types open on a date, by name, or all with toutes. */
export function fetchTypesSuspension(options: PeriodeOptions = {}): Promise<TypeSuspension[]> {
  return request<TypeSuspension[]>(`/api/referentiels/types-suspension/${periode(options)}`)
}

/** Sanction types open on a date, by name, or all with toutes. */
export function fetchTypesSanction(options: PeriodeOptions = {}): Promise<TypeSanction[]> {
  return request<TypeSanction[]>(`/api/referentiels/types-sanction/${periode(options)}`)
}

/** Distinction types open on a date, by name, or all with toutes. */
export function fetchTypesDistinction(options: PeriodeOptions = {}): Promise<TypeDistinction[]> {
  return request<TypeDistinction[]>(`/api/referentiels/types-distinction/${periode(options)}`)
}

/** Absence types open on a date, by name, or all with toutes. */
export function fetchTypesAbsence(options: PeriodeOptions = {}): Promise<TypeAbsence[]> {
  return request<TypeAbsence[]>(`/api/referentiels/types-absence/${periode(options)}`)
}

/** Public holidays open on a date (the API defaults to today), in calendar order, or all. */
export function fetchMajorationsHeures(options: PeriodeOptions = {}): Promise<MajorationHeures[]> {
  return request<MajorationHeures[]>(`/api/referentiels/majorations-heures/${periode(options)}`)
}

export function fetchTypesStage(options: PeriodeOptions = {}): Promise<TypeStage[]> {
  return request<TypeStage[]>(`/api/referentiels/types-stage/${periode(options)}`)
}

export function fetchJoursFeries(options: PeriodeOptions = {}): Promise<JourFerie[]> {
  return request<JourFerie[]>(`/api/referentiels/jours-feries/${periode(options)}`)
}

/** Banks open on a date (the API defaults to today), by name, or all with toutes. */
export function fetchBanques(options: PeriodeOptions = {}): Promise<Banque[]> {
  return request<Banque[]>(`/api/referentiels/banques/${periode(options)}`)
}

/** General parameter values open on a date (the API defaults to today), in key order, or all. */
export function fetchParametres(options: PeriodeOptions = {}): Promise<Parametre[]> {
  return request<Parametre[]>(`/api/referentiels/parametres/${periode(options)}`)
}

/** An alert type (alert engine D5): lead times in days, largest first, and the profiles
 * who receive its alerts. Created by the backend's migrations, corrected in place. */
export interface TypeAlerte {
  id: number
  code: string
  nom: string
  delais_jours: number[]
  actif: boolean
  groupes: number[]
  groupes_noms: string[]
}

export interface Groupe {
  id: number
  name: string
}

const TYPES_ALERTE = '/api/referentiels/types-alerte/'

export function fetchTypesAlerte(): Promise<TypeAlerte[]> {
  return request<TypeAlerte[]>(TYPES_ALERTE)
}

export function fetchGroupesAlerte(): Promise<Groupe[]> {
  return request<Groupe[]>(`${TYPES_ALERTE}groupes/`)
}

export function corrigerTypeAlerte(
  id: number,
  data: Partial<Pick<TypeAlerte, 'nom' | 'delais_jours' | 'actif' | 'groupes'>>,
): Promise<TypeAlerte> {
  return request<TypeAlerte>(`${TYPES_ALERTE}${id}/`, { method: 'PATCH', body: data })
}

/** "90, 30" or "90 30" as [90, 30]; null when a part is not a whole number. */
export function lireDelais(texte: string): number[] | null {
  const parts = texte.split(/[\s,;]+/).filter(Boolean)
  if (parts.some((p) => !/^\d+$/.test(p))) return null
  return parts.map(Number)
}
