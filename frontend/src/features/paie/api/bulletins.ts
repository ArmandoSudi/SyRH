import { fetchFichier, request, upload, type Fichier } from '@/shared/utils/http'

// The payslips as PDF, and the versions of their header (specs/2026-12-16-payslip-pdf).

/** The payslips of a month in one file, or an agent's; refused while the month has no saved figures
 * (D1). */
export function fetchBulletins(mois: string, agent?: number): Promise<Fichier> {
  const chemin = agent === undefined ? '' : `${agent}/`
  return fetchFichier(`/api/paie/bulletins/${chemin}?mois=${mois}`)
}

export interface EnTete {
  id: number
  date_effet: string
  adresse: string
  /** It has its own logo, instead of the ARPTC's that SyRH comes with. */
  logo: boolean
  /** Why it can no longer be corrected; "" when it can (D18). */
  correction_refusee: string
}

export interface EnTeteSaisi {
  date_effet: string | null
  adresse: string
  logo: File | null
  /** Go back to the logo SyRH comes with. */
  logo_arptc: boolean
}

const BASE = '/api/paie/en-tetes/'

function formulaire(saisi: EnTeteSaisi): FormData {
  const form = new FormData()
  if (saisi.date_effet) form.append('date_effet', saisi.date_effet)
  form.append('adresse', saisi.adresse)
  if (saisi.logo) form.append('logo', saisi.logo)
  if (saisi.logo_arptc) form.append('logo_arptc', 'true')
  return form
}

/** The versions, newest first. */
export function fetchEnTetes(): Promise<EnTete[]> {
  return request<EnTete[]>(BASE)
}

export function creerEnTete(saisi: EnTeteSaisi): Promise<EnTete> {
  return upload<EnTete>(BASE, formulaire(saisi))
}

export function corrigerEnTete(id: number, saisi: EnTeteSaisi): Promise<EnTete> {
  return upload<EnTete>(`${BASE}${id}/`, formulaire(saisi), undefined, 'PATCH')
}

/** An invented payslip with the header being typed; nothing is saved (D19). `version` is the one
 * being corrected, whose logo stays until another is chosen. */
export function fetchSpecimen(saisi: EnTeteSaisi, version: number | null): Promise<Fichier> {
  const form = formulaire(saisi)
  if (version !== null) form.append('version', String(version))
  return fetchFichier(`${BASE}specimen/`, form)
}
