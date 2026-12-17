import { BASES, MODES_CALCUL, NATURES, ORGANISMES, ROLES } from '@/features/paie/api/rubriques'
import type { TableEditable, Valeurs } from '@/features/referentiels/api/edition'
import { EVENEMENTS } from '@/features/referentiels/components/pieces'
import { PARAMETRES } from '@/features/referentiels/components/parametres'
import { TRANCHES } from '@/features/referentiels/components/tranches'

/** What kind of input a field needs in the edit dialog (reference data screens D12). */
export type Genre = 'texte' | 'oui-non' | 'choix' | 'nombre' | 'date' | 'parent'

/** Tables a parent field picks from, among their rows open today (tree reference D11). */
export type Source = 'sites' | 'unites' | 'categories' | 'grades' | 'types-document'

export interface Champ {
  nom: string
  libelle: string
  genre: Genre
  requis?: boolean
  aide?: string
  choix?: { value: string | number; label: string }[]
  /** For a parent field: the table to pick from. */
  source?: Source
  /** For a parent field: which rows fit the form's other values (a unit's level). */
  filtre?: (row: Valeurs, valeurs: Valeurs) => boolean
  /** Reads the field's value from a row, when the API returns it another way (a nested site). */
  lire?: (row: Valeurs) => unknown
  /** Never changes after creation: read-only when correcting (D8, tree reference D2). */
  fixe?: boolean
  /** Also kept when replacing: the successor is the same parameter or the same event. */
  garde?: boolean
  /** The value of an empty form, when it is not the genre's (an exit reason's « agents »). */
  defaut?: unknown
  /** Shown only when the form's values call for it (a pay item's base); hidden, it is sent
   * empty (pay items D4). */
  si?: (valeurs: Valeurs) => boolean
  /** What the server takes for no choice, when it is not null (a pay item's organisme). */
  vide?: string
}

export interface Edition {
  table: TableEditable
  /** The Django app of the model, for its permissions; 'referentiels' unless said. */
  app?: string
  /** Django model name, for the add_… / change_… permissions (D10). */
  modele: string
  /** "une fonction", for the dialog titles. */
  un: string
  /** "Fonction enregistrée.", once saved (D13). */
  confirmation: string
  champs: Champ[]
  /** The date fields; DATES unless the table has no opening date (sites). */
  dates?: Champ[]
  /** False when rows cannot be replaced at a date (sites, tree reference D1). */
  remplacable?: boolean
  /** True when replacing a row carries its children over: show the preview (D9, D16). */
  suite?: boolean
}

/** A function's level in the validation circuit, highest first (validation workflow D1). */
export const NIVEAUX_HIERARCHIQUES: { value: number; label: string }[] = [
  { value: 4, label: 'Directeur' },
  { value: 3, label: 'Chef de service' },
  { value: 2, label: 'Chef de bureau' },
  { value: 1, label: 'Attaché de bureau' },
]

/** The months, for a holiday's date (annual leave D1). */
export const MOIS = [
  'janvier',
  'février',
  'mars',
  'avril',
  'mai',
  'juin',
  'juillet',
  'août',
  'septembre',
  'octobre',
  'novembre',
  'décembre',
]

/** The pay effects of an absence type, as the API words them (absence types D2). */
export const EFFETS_PAIE: { value: string; label: string }[] = [
  { value: 'remuneree', label: 'Rémunérée' },
  { value: 'transport_retenu', label: 'Transport non versé' },
  { value: 'retenue_salaire', label: 'Retenue sur salaire' },
  { value: 'non_remuneree', label: 'Non rémunérée' },
]

// The absences with rules of their own (maternity and sickness D1).
const NATURES_ABSENCE = [
  { value: 'ordinaire', label: 'Ordinaire' },
  { value: 'maladie', label: 'Maladie' },
  { value: 'maternite', label: 'Maternité' },
]

const CODE: Champ = { nom: 'code', libelle: 'Code', genre: 'texte', requis: true }
const NOM: Champ = { nom: 'nom', libelle: 'Nom', genre: 'texte', requis: true }
const PIECE: Champ = {
  nom: 'type_document',
  libelle: 'Pièce exigée',
  genre: 'parent',
  source: 'types-document',
  requis: true,
  aide: 'Choisie parmi les types de pièce ouverts.',
}
const RANG: Champ = {
  nom: 'rang',
  libelle: 'Rang',
  genre: 'nombre',
  requis: true,
  aide: 'Un rang plus élevé désigne un niveau plus élevé.',
}

/** The opening and closing dates every row has, after its own fields. */
export const DATES: Champ[] = [
  { nom: 'date_ouverture', libelle: "Date d'ouverture", genre: 'date', requis: true },
  {
    nom: 'date_fermeture',
    libelle: 'Date de fermeture',
    genre: 'date',
    aide: 'Premier jour où la ligne ne s’applique plus. Vide : toujours ouverte.',
  },
]

/** Levels of the organisation: a parent's level is strictly lower (organisation D2). */
export const NIVEAUX: Record<string, number> = {
  direction: 1,
  departement: 2,
  service: 3,
  bureau: 4,
}
export const TYPES_UNITE = [
  { value: 'direction', label: 'Direction' },
  { value: 'departement', label: 'Département' },
  { value: 'service', label: 'Service' },
  { value: 'bureau', label: 'Bureau' },
]

export const EDITIONS: Record<TableEditable, Edition> = {
  fonctions: {
    table: 'fonctions',
    modele: 'fonction',
    un: 'une fonction',
    confirmation: 'Fonction enregistrée.',
    champs: [
      CODE,
      NOM,
      {
        nom: 'nature',
        libelle: 'Nature',
        genre: 'choix',
        requis: true,
        choix: [
          { value: 'responsabilite', label: 'Responsabilité' },
          { value: 'execution', label: 'Exécution' },
        ],
      },
      {
        nom: 'niveau_hierarchique',
        libelle: 'Niveau hiérarchique',
        genre: 'choix',
        aide: 'Place dans le circuit de validation. Sans niveau, la fonction compte comme attaché de bureau.',
        choix: NIVEAUX_HIERARCHIQUES,
      },
    ],
  },
  'types-contrat': {
    table: 'types-contrat',
    modele: 'typecontrat',
    un: 'un type de contrat',
    confirmation: 'Type de contrat enregistré.',
    champs: [
      CODE,
      NOM,
      {
        nom: 'duree_determinee',
        libelle: 'Durée déterminée',
        genre: 'oui-non',
        aide: 'Un contrat de ce type doit avoir une date de fin.',
      },
      {
        nom: 'periode_essai',
        libelle: "Période d'essai",
        genre: 'oui-non',
        aide: 'Un contrat de ce type peut comporter une période d’essai.',
      },
    ],
  },
  'majorations-heures': {
    table: 'majorations-heures',
    modele: 'majorationheures',
    un: 'une majoration',
    confirmation: 'Majoration enregistrée.',
    champs: [
      {
        nom: 'tranche',
        libelle: 'Tranche',
        genre: 'choix',
        requis: true,
        fixe: true,
        garde: true,
        choix: TRANCHES.map(({ tranche, libelle }) => ({ value: tranche, label: libelle })),
      },
      {
        nom: 'taux',
        libelle: 'Majoration (%)',
        genre: 'nombre',
        requis: true,
        aide: 'De 0 à 300 %, en plus du taux horaire.',
      },
    ],
  },
  'jours-feries': {
    table: 'jours-feries',
    modele: 'jourferie',
    un: 'un jour férié',
    confirmation: 'Jour férié enregistré.',
    champs: [
      NOM,
      { nom: 'jour', libelle: 'Jour', genre: 'nombre', requis: true, garde: true },
      {
        nom: 'mois',
        libelle: 'Mois',
        genre: 'choix',
        requis: true,
        garde: true,
        choix: MOIS.map((label, i) => ({ value: i + 1, label })),
      },
      {
        nom: 'annee',
        libelle: 'Année',
        genre: 'nombre',
        aide: 'Vide : le jour revient chaque année. Renseignée : cette année seulement.',
      },
    ],
  },
  'types-stage': {
    table: 'types-stage',
    modele: 'typestage',
    un: 'un type de stage',
    confirmation: 'Type de stage enregistré.',
    champs: [CODE, NOM],
  },
  banques: {
    table: 'banques',
    modele: 'banque',
    un: 'une banque',
    confirmation: 'Banque enregistrée.',
    champs: [
      CODE,
      NOM,
      {
        nom: 'swift',
        libelle: 'Code SWIFT/BIC',
        genre: 'texte',
        aide: '8 ou 11 caractères, par exemple ABCDCDKI. Facultatif.',
      },
    ],
  },
  'motifs-sortie': {
    table: 'motifs-sortie',
    modele: 'motifsortie',
    un: 'un motif de sortie',
    confirmation: 'Motif de sortie enregistré.',
    champs: [
      CODE,
      NOM,
      PIECE,
      {
        nom: 'retraite',
        libelle: 'Retraite',
        genre: 'oui-non',
        aide: 'Compté dans les prévisions et alertes de départ à la retraite.',
      },
      {
        nom: 'deces',
        libelle: 'Décès',
        genre: 'oui-non',
        aide: 'La sortie profite aux ayants droit.',
      },
      {
        nom: 'agents',
        libelle: 'S’applique aux agents',
        genre: 'oui-non',
        defaut: true,
        aide: 'Proposé à la sortie d’un agent.',
      },
      {
        nom: 'stagiaires',
        libelle: 'S’applique aux stagiaires',
        genre: 'oui-non',
        aide: 'Pour la fin d’un stagiaire.',
      },
      {
        nom: 'consultants',
        libelle: 'S’applique aux consultants',
        genre: 'oui-non',
        aide: 'Pour la fin d’un consultant.',
      },
    ],
  },
  'types-sanction': {
    table: 'types-sanction',
    modele: 'typesanction',
    un: 'un type de sanction',
    confirmation: 'Type de sanction enregistré.',
    champs: [
      CODE,
      NOM,
      PIECE,
      {
        nom: 'retenue',
        libelle: 'Retenue sur traitement',
        genre: 'oui-non',
        aide: 'La sanction retient une part du salaire ; ne change plus une fois utilisée.',
      },
      {
        nom: 'datee',
        libelle: 'Avec période',
        genre: 'oui-non',
        aide: "La sanction court jusqu'à une date de fin (mise à pied).",
      },
    ],
  },
  'types-distinction': {
    table: 'types-distinction',
    modele: 'typedistinction',
    un: 'un type de distinction',
    confirmation: 'Type de distinction enregistré.',
    champs: [
      CODE,
      NOM,
      PIECE,
      {
        nom: 'montant',
        libelle: 'Avec montant',
        genre: 'oui-non',
        aide: "La distinction s'accompagne d'une somme versée une fois.",
      },
    ],
  },
  'types-absence': {
    table: 'types-absence',
    modele: 'typeabsence',
    un: "un type d'absence",
    confirmation: "Type d'absence enregistré.",
    champs: [
      CODE,
      NOM,
      {
        nom: 'nature',
        libelle: 'Nature',
        genre: 'choix',
        requis: true,
        choix: NATURES_ABSENCE,
        aide: 'Maladie : cumul suivi sur 12 mois. Maternité : SyRH fixe le dernier jour. Les deux demandent une durée maximale.',
      },
      {
        nom: 'effet_paie',
        libelle: 'Effet sur la paie',
        genre: 'choix',
        requis: true,
        choix: EFFETS_PAIE,
        aide: "Ce que les jours d'absence changent à la paie ; ne change plus une fois utilisé.",
      },
      { ...PIECE, requis: false, aide: "La pièce que l'absence doit porter, s'il y en a une." },
      {
        nom: 'duree_max',
        libelle: 'Durée maximale',
        genre: 'nombre',
        aide: "Au-delà, l'absence est refusée. Vide s'il n'y a pas de limite.",
      },
      {
        nom: 'unite_duree',
        libelle: 'Unité de la durée',
        genre: 'choix',
        choix: [
          { value: 'jours', label: 'jours' },
          { value: 'mois', label: 'mois' },
        ],
      },
      {
        nom: 'compte_conge',
        libelle: 'Compte sur le congé annuel',
        genre: 'oui-non',
        aide: 'Les jours pris sont retirés du solde de congé ; le type doit être « Rémunérée ».',
      },
      {
        nom: 'avec_validation',
        libelle: 'Avec validation',
        genre: 'oui-non',
        aide: 'Les absences de ce type passent par le circuit de validation.',
      },
      {
        nom: 'compte_absenteisme',
        libelle: "Compte dans l'absentéisme",
        genre: 'oui-non',
        aide: 'Les jours entrent dans le taux de la page « Présences », mois passés compris.',
      },
    ],
  },
  'types-suspension': {
    table: 'types-suspension',
    modele: 'typesuspension',
    un: 'une position de suspension',
    confirmation: 'Position de suspension enregistrée.',
    champs: [
      CODE,
      NOM,
      {
        nom: 'evenement',
        libelle: 'Nature',
        genre: 'choix',
        requis: true,
        aide: "Fixe l'événement et le statut de l'agent ; ne change plus une fois utilisée.",
        choix: [
          { value: 'disponibilite', label: 'Mise en disponibilité' },
          { value: 'detachement', label: 'Détachement' },
        ],
      },
      PIECE,
      {
        nom: 'compte_anciennete',
        libelle: "Compte dans l'ancienneté",
        genre: 'oui-non',
        aide: 'La période compte dans l’ancienneté et les 30 ans de carrière.',
      },
      {
        nom: 'duree_max_mois',
        libelle: 'Durée maximale (mois)',
        genre: 'nombre',
        aide: 'Vide : fixée par la décision.',
      },
      {
        nom: 'renouvellements_max',
        libelle: 'Renouvellements maximum',
        genre: 'nombre',
        aide: 'Vide : sans limite.',
      },
    ],
  },
  parametres: {
    table: 'parametres',
    modele: 'parametre',
    un: 'une valeur de paramètre',
    confirmation: 'Paramètre enregistré.',
    champs: [
      {
        nom: 'cle',
        libelle: 'Paramètre',
        genre: 'choix',
        requis: true,
        fixe: true,
        garde: true,
        choix: PARAMETRES.map(({ cle, libelle }) => ({ value: cle, label: libelle })),
      },
      { nom: 'valeur', libelle: 'Valeur', genre: 'nombre', requis: true },
    ],
  },
  sites: {
    table: 'sites',
    modele: 'site',
    un: 'un site',
    confirmation: 'Site enregistré.',
    remplacable: false,
    champs: [
      CODE,
      NOM,
      { nom: 'ville', libelle: 'Ville', genre: 'texte', requis: true },
      {
        nom: 'siege',
        libelle: 'Siège',
        genre: 'oui-non',
        aide: 'Un seul site ouvert peut être le siège.',
      },
    ],
    dates: DATES.filter((d) => d.nom === 'date_fermeture'),
  },
  unites: {
    table: 'unites',
    modele: 'uniteorganisationnelle',
    un: 'une unité',
    confirmation: 'Unité enregistrée.',
    suite: true,
    champs: [
      {
        nom: 'type',
        libelle: 'Type',
        genre: 'choix',
        requis: true,
        fixe: true,
        choix: TYPES_UNITE,
      },
      CODE,
      NOM,
      {
        nom: 'parent',
        libelle: 'Unité parente',
        genre: 'parent',
        source: 'unites',
        fixe: true,
        aide: 'Une unité d’un niveau supérieur. Vide pour une direction.',
        filtre: (row, valeurs) =>
          (NIVEAUX[String(row.type)] ?? 0) < (NIVEAUX[String(valeurs.type)] ?? 0),
      },
      {
        nom: 'site_id',
        libelle: 'Site',
        genre: 'parent',
        source: 'sites',
        requis: true,
        fixe: true,
        lire: (row) => (row.site as { id?: number } | null)?.id ?? null,
      },
    ],
  },
  categories: {
    table: 'categories',
    modele: 'categorie',
    un: 'une catégorie',
    confirmation: 'Catégorie enregistrée.',
    suite: true,
    champs: [CODE, NOM, RANG],
  },
  grades: {
    table: 'grades',
    modele: 'grade',
    un: 'un grade',
    confirmation: 'Grade enregistré.',
    suite: true,
    champs: [
      {
        nom: 'categorie',
        libelle: 'Catégorie',
        genre: 'parent',
        source: 'categories',
        requis: true,
        fixe: true,
      },
      CODE,
      NOM,
      RANG,
    ],
  },
  echelons: {
    table: 'echelons',
    modele: 'echelon',
    un: 'un échelon',
    confirmation: 'Échelon enregistré.',
    champs: [
      {
        nom: 'grade',
        libelle: 'Grade',
        genre: 'parent',
        source: 'grades',
        requis: true,
        fixe: true,
      },
      { nom: 'numero', libelle: 'Numéro', genre: 'nombre', requis: true },
    ],
  },
  'types-document': {
    table: 'types-document',
    modele: 'typedocument',
    un: 'un type de pièce',
    confirmation: 'Type de pièce enregistré.',
    suite: true,
    champs: [CODE, NOM],
  },
  'pieces-requises': {
    table: 'pieces-requises',
    modele: 'piecerequise',
    un: 'une pièce exigée',
    confirmation: 'Pièce exigée enregistrée.',
    champs: [
      {
        nom: 'evenement',
        libelle: 'Événement',
        genre: 'choix',
        requis: true,
        fixe: true,
        garde: true,
        choix: EVENEMENTS.map(({ value, label }) => ({ value, label })),
      },
      { ...PIECE, fixe: true },
      {
        nom: 'obligatoire',
        libelle: 'Obligatoire',
        genre: 'oui-non',
        aide: 'Une pièce obligatoire manquante bloque la validation de l’événement.',
      },
    ],
  },
  // Pay items, edited by Rémunération and its chef (pay items D4, D10, D11).
  'rubriques-paie': {
    table: 'rubriques-paie',
    app: 'paie',
    modele: 'rubriquepaie',
    un: 'une rubrique de paie',
    confirmation: 'Rubrique de paie enregistrée.',
    champs: [
      CODE,
      { nom: 'libelle', libelle: 'Libellé', genre: 'texte', requis: true },
      {
        nom: 'libelle_en',
        libelle: 'Libellé anglais',
        genre: 'texte',
        requis: true,
        aide: 'Pour le bulletin bilingue.',
      },
      { nom: 'nature', libelle: 'Nature', genre: 'choix', requis: true, choix: NATURES },
      {
        nom: 'mode_calcul',
        libelle: 'Mode de calcul',
        genre: 'choix',
        requis: true,
        choix: MODES_CALCUL,
        defaut: 'montant_saisi',
      },
      {
        nom: 'base',
        libelle: 'Base',
        genre: 'choix',
        requis: true,
        choix: BASES,
        aide: 'Ce à quoi s’applique le taux.',
        si: (v) => v.mode_calcul === 'taux_base',
      },
      {
        nom: 'role',
        libelle: 'Rôle',
        genre: 'choix',
        requis: true,
        choix: ROLES,
        aide: 'Ce que SyRH calcule. Une seule rubrique ouverte par rôle.',
        si: (v) => v.mode_calcul === 'calcule',
      },
      {
        nom: 'organisme',
        libelle: 'Organisme',
        genre: 'choix',
        choix: ORGANISMES,
        vide: '',
        aide: 'À qui SyRH la déclare, dans « États et déclarations ». Vide : à personne.',
        si: (v) => v.nature === 'retenue' || v.nature === 'cotisation_patronale',
      },
      {
        nom: 'imposable',
        libelle: 'Imposable',
        genre: 'oui-non',
        aide: 'Sans effet sur une rubrique ajoutée : l’IPR porte sur le seul salaire de base.',
      },
      {
        nom: 'cotisable',
        libelle: 'Cotisable',
        genre: 'oui-non',
        aide: 'Sans effet sur une rubrique ajoutée : la CNSS porte sur le seul salaire de base.',
      },
      {
        nom: 'ordre',
        libelle: 'Ordre',
        genre: 'nombre',
        requis: true,
        aide: 'Place sur le bulletin, parmi les rubriques de même nature.',
      },
    ],
  },
}

type Can = (permission: string) => boolean

export function peutAjouter(can: Can, edition: Edition): boolean {
  return can(`${edition.app ?? 'referentiels'}.add_${edition.modele}`)
}

export function peutModifier(can: Can, edition: Edition): boolean {
  return can(`${edition.app ?? 'referentiels'}.change_${edition.modele}`)
}

/** Closing a row and opening its successor needs both (D6); sites have no successor. */
export function peutRemplacer(can: Can, edition: Edition): boolean {
  return edition.remplacable !== false && peutAjouter(can, edition) && peutModifier(can, edition)
}
