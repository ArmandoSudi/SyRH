import type { Anciennete } from '@/features/agents/api/agents'
import type { EvenementEtat, OperationEvenement } from '@/features/agents/api/evenements'
import type { Unite } from '@/features/referentiels/api/referentiels'
import { effetSanction, formatFrancs } from '@/features/agents/components/sanctions'
import { formatDate } from '@/shared/utils/dates'

/** Nom, postnom and prénom, as the file prints them. */
export function nomComplet(agent: { nom: string; postnom: string; prenom: string }): string {
  return [agent.nom, agent.postnom, agent.prenom].filter(Boolean).join(' ')
}

function pluriel(n: number, singulier: string, plurielForme = `${singulier}s`): string {
  return `${n} ${n > 1 ? plurielForme : singulier}`
}

/** "12 ans 3 mois", "1 an", "5 mois", "moins d'un mois"; a dash without seniority (D7). */
export function formatAnciennete(
  anciennete: Pick<Anciennete, 'annees' | 'mois' | 'jours'> | null | undefined,
): string {
  if (!anciennete) return '—'
  const { annees, mois } = anciennete
  const parts: string[] = []
  if (annees > 0) parts.push(pluriel(annees, 'an'))
  if (mois > 0) parts.push(`${mois} mois`)
  return parts.length ? parts.join(' ') : "moins d'un mois"
}

/** What qualifies the seniority (seniority D9): the days not counted, then the next
 * annuité or that it is stopped. Empty without anything to say. */
export function detailAnciennete(anciennete: Anciennete | null | undefined): string[] {
  if (!anciennete) return []
  const lignes: string[] = []
  const n = anciennete.jours_non_comptes ?? 0
  if (n > 0) lignes.push(`dont ${pluriel(n, 'jour')} non ${n > 1 ? 'comptés' : 'compté'}`)
  if (anciennete.suspendue) lignes.push('Annuité suspendue')
  else if (anciennete.prochaine_annuite)
    lignes.push(`Prochaine annuité le ${formatDate(anciennete.prochaine_annuite)}`)
  return lignes
}

/** "40 ans". */
export function formatAge(age: number): string {
  return pluriel(age, 'an')
}

/** What an event records, in one line (D6). */
export function detailEvenement(evenement: EvenementEtat): string {
  const d = evenement.details
  switch (evenement.modele) {
    case 'contrat': {
      const periode = d.date_fin
        ? `du ${formatDate(d.date_debut)} au ${formatDate(d.date_fin)}`
        : `depuis le ${formatDate(d.date_debut)}`
      const essai = d.fin_periode_essai ? `, essai jusqu'au ${formatDate(d.fin_periode_essai)}` : ''
      return `${d.type_nom} (${d.type_code}) ${periode}${essai}`
    }
    case 'affectation': {
      const poste = `${d.unite_code} — ${d.unite_nom} · ${d.fonction_nom}`
      // Transfers D15: the decision behind a transfer or a function change.
      return d.reference_decision
        ? `${poste} · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : poste
    }
    case 'classement': {
      const classement = `Grade ${d.grade_code} — ${d.grade_nom}, échelon ${d.echelon_numero} (catégorie ${d.categorie_code})`
      // Promotions D15: the decision behind a promotion or an advancement.
      return d.reference_decision
        ? `${classement} · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : classement
    }
    case 'conjoint':
      return [d.nom, d.postnom, d.prenom].filter(Boolean).join(' ')
    case 'findependance':
      return `${d.lien} : ${d.dependant} — ${d.motif_libelle}`
    case 'enfant':
      return `${d.sexe === 'F' ? 'Fille' : 'Fils'} : ${[d.nom, d.postnom, d.prenom].filter(Boolean).join(' ')}`
    case 'interim': {
      // Interims D9: the post, the replaced holder, the period and the decision.
      const remplace = d.titulaire_nom
        ? `en remplacement de ${d.titulaire_nom} (${d.titulaire_matricule})`
        : 'poste vacant'
      const periode = `du ${formatDate(d.date_debut)} au ${formatDate(d.date_fin)}`
      const decision = d.reference_decision
        ? ` · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : ''
      return `${d.fonction_nom}, ${d.unite_code} — ${remplace}, ${periode}${decision}`
    }
    case 'suspension': {
      // Suspensions D12: the type, the period, a renewal and the decision.
      const renouvellement = d.renouvelle ? ' (renouvellement)' : ''
      const decision = d.reference_decision
        ? ` · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : ''
      return `${d.type_nom}${renouvellement} du ${formatDate(d.date_debut)} au ${formatDate(d.date_fin)}${decision}`
    }
    case 'sortie': {
      // Exit D15: the reason, the last day and the decision.
      const decision = d.reference_decision
        ? ` · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : ''
      return `${d.motif_nom}, dernier jour de service le ${formatDate(d.date_sortie)}${decision}`
    }
    case 'reprise': {
      const decision = d.reference_decision
        ? ` · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : ''
      return `Reprise le ${formatDate(d.date_reprise)}, fin de la suspension (${d.type_nom}) commencée le ${formatDate(d.suspension_debut)}${decision}`
    }
    case 'sanction':
    case 'distinction': {
      // Sanctions and distinctions D15: the type, its effect, the reason and the decision.
      const effet =
        evenement.modele === 'sanction'
          ? effetSanction(d)
          : d.montant
            ? formatFrancs(d.montant)
            : ''
      const decision = d.reference_decision
        ? ` · décision ${d.reference_decision} du ${formatDate(d.date_decision)}`
        : ''
      return [d.type_nom, effet, d.motif].filter(Boolean).join(' · ') + decision
    }
    case 'absence': {
      // Absences D16: the type, the days and the reason.
      const fin = d.date_fin_reelle ?? d.date_fin
      const jours = d.duree === 1 ? '1 jour' : `${d.duree} jours`
      const reel = d.date_fin_reelle ? ` (retour anticipé, ${formatDate(d.date_fin)} prévu)` : ''
      return [
        `${d.type_nom} du ${formatDate(d.date_debut)} au ${formatDate(fin)}${reel}, ${jours}`,
        d.motif,
      ]
        .filter(Boolean)
        .join(' · ')
    }
  }
}

/** The label of each kind of row inside an event. */
export const MODELE_LIBELLE: Record<EvenementEtat['modele'], string> = {
  contrat: 'Contrat',
  affectation: 'Affectation',
  classement: 'Classement',
  conjoint: 'Épouse',
  enfant: 'Enfant',
  findependance: 'Fin de qualité',
  interim: 'Intérim',
  suspension: 'Suspension',
  reprise: 'Reprise de service',
  sortie: 'Sortie',
  sanction: 'Sanction',
  distinction: 'Distinction',
  absence: 'Absence',
}

/** One step of the timeline: the rows of one event on one day (D5). */
export interface EtapeChronologie {
  cle: string
  date: string
  libelle: string
  lignes: EvenementEtat[]
  manquantes: number
  /** The step's operation, null when entered before the workflow (validation D21). */
  operation: OperationEvenement | null
}

/**
 * The events, newest first as the server sends them, grouped by day and kind: the
 * assignment and classification of the hiring (kind null) join that day's Engagement.
 */
export function chronologie(evenements: EvenementEtat[]): EtapeChronologie[] {
  const etapes: EtapeChronologie[] = []
  const parCle = new Map<string, EtapeChronologie>()
  for (const evenement of evenements) {
    const genre = evenement.evenement ?? 'engagement'
    const cle = `${evenement.date}-${genre}`
    let etape = parCle.get(cle)
    if (!etape) {
      etape = {
        cle,
        date: evenement.date,
        libelle: 'Engagement',
        lignes: [],
        manquantes: 0,
        operation: null,
      }
      parCle.set(cle, etape)
      etapes.push(etape)
    }
    if (evenement.evenement) etape.libelle = evenement.evenement_libelle
    etape.lignes.push(evenement)
    etape.manquantes += evenement.manquantes.length
    etape.operation ??= evenement.operation
  }
  return etapes
}

/** "Complet", "1 pièce manquante", "3 pièces manquantes". */
export function etatPieces(manquantes: number): string {
  if (manquantes === 0) return 'Complet'
  return manquantes > 1 ? `${manquantes} pièces manquantes` : '1 pièce manquante'
}

/** A unit and its parents, from the top: "DG › DRH › SCAR" (D7). */
export function cheminUnite(unites: Unite[], id: number): Unite[] {
  const parId = new Map(unites.map((u) => [u.id, u]))
  const chemin: Unite[] = []
  const vus = new Set<number>()
  let courante = parId.get(id)
  while (courante && !vus.has(courante.id)) {
    chemin.unshift(courante)
    vus.add(courante.id)
    courante = courante.parent === null ? undefined : parId.get(courante.parent)
  }
  return chemin
}
