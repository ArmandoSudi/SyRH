import type { StatutOperation } from '@/features/validations/api/validations'
import { ApiError } from '@/shared/utils/http'

/** The tag colour of an operation's status (validation workflow D21). */
export function statutOperationSeverity(statut: StatutOperation | undefined): string {
  switch (statut) {
    case 'validee':
      return 'success'
    case 'soumise':
    case 'a_approuver':
      return 'info'
    case 'rejetee':
      return 'danger'
    default:
      return 'secondary'
  }
}

/** Statuses the author may still change and submit. */
export function modifiable(statut: StatutOperation | undefined): boolean {
  return statut === 'brouillon' || statut === 'rejetee'
}

/** "Aujourd'hui", "1 jour", "3 jours". */
export function formatAttente(jours: number | null): string {
  if (jours === null) return '—'
  if (jours === 0) return "Aujourd'hui"
  return jours > 1 ? `${jours} jours` : '1 jour'
}

/** Every French message of a refusal: the general one and those of each field. */
export function messagesErreur(e: unknown): string[] {
  if (e instanceof ApiError) {
    const champs = Object.values(e.fieldErrors).flat()
    if (champs.length) return champs
    return [e.message]
  }
  return [e instanceof Error ? e.message : String(e)]
}
