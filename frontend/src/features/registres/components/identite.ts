import type { Identite, Personne } from '@/features/registres/api/registres'
import { localDate, parseDate } from '@/shared/utils/dates'

/** The identity as typed, its birth date a Date. */
export type IdentiteForm = Omit<Identite, 'date_naissance'> & { date_naissance: Date | null }

export const identiteVide = (): IdentiteForm => ({
  nom: '',
  postnom: '',
  prenom: '',
  sexe: '',
  date_naissance: null,
  lieu_naissance: '',
  nationalite: 'Congolaise',
  telephone: '',
  courriel: '',
})

export const identiteDe = (p: Personne): IdentiteForm => ({
  nom: p.nom,
  postnom: p.postnom,
  prenom: p.prenom,
  sexe: p.sexe,
  date_naissance: parseDate(p.date_naissance),
  lieu_naissance: p.lieu_naissance,
  nationalite: p.nationalite,
  telephone: p.telephone ?? '',
  courriel: p.courriel ?? '',
})

/** What is sent: the phone and email alone once the identity is fixed (interns D5). */
export function identiteSaisie(form: IdentiteForm, fixe: boolean): Partial<Identite> {
  const contact = { telephone: form.telephone.trim(), courriel: form.courriel.trim() }
  if (fixe) return contact
  return {
    nom: form.nom.trim(),
    postnom: form.postnom.trim(),
    prenom: form.prenom.trim(),
    sexe: form.sexe,
    date_naissance: form.date_naissance ? localDate(form.date_naissance) : null,
    lieu_naissance: form.lieu_naissance.trim(),
    nationalite: form.nationalite.trim(),
    ...contact,
  }
}
