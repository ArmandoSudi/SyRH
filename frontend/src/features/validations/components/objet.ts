import type { Operation } from '@/features/validations/api/validations'
import { nomMois } from '@/shared/utils/dates'

/** What an operation is about: an agent, an intern, a day labourer, an invoice, or the month of a
 * statement for pay. */
export function objetOperation(operation: Operation): string {
  const { agent, mois, stagiaire, journalier, facture, plan } = operation
  if (agent) return `${agent.nom} (${agent.matricule})`
  if (facture) return `${facture.numero} (${facture.prestataire})`
  if (plan) return `${plan.annee}, version ${plan.numero}`
  if (stagiaire) return stagiaire.nom
  if (journalier) return journalier.nom
  return mois ? nomMois(mois) : '—'
}
