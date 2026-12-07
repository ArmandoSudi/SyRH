import type { Operation } from '@/features/validations/api/validations'
import { nomMois } from '@/shared/utils/dates'

/** What an operation is about: an agent, or the month of an absence statement. */
export function objetOperation({ agent, mois }: Operation): string {
  if (agent) return `${agent.nom} (${agent.matricule})`
  return mois ? nomMois(mois) : '—'
}
