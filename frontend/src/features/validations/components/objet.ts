import type { Operation } from '@/features/validations/api/validations'
import { nomMois } from '@/shared/utils/dates'

/** What an operation is about: an agent, an intern, or the month of a statement for pay. */
export function objetOperation({ agent, mois, stagiaire }: Operation): string {
  if (agent) return `${agent.nom} (${agent.matricule})`
  if (stagiaire) return stagiaire.nom
  return mois ? nomMois(mois) : '—'
}
