import { request } from '@/shared/utils/http'

/** What an agent owes on the care, and nothing of the care itself (agent share D10). */
export interface QuotePart {
  agent: number
  matricule: string
  nom: string
  usd: string
  cdf: string
  /** False: no day of service in the month, it stays for later. */
  en_service: boolean
}

export interface QuotesParts {
  blocage: string
  agents: QuotePart[]
  rubriques: { id: number; code: string; libelle: string }[]
}

export interface Reprise {
  saisies: number
  absents: string[]
  deja: string[]
}

const QUOTES_PARTS = '/api/paie/quotes-parts/'

export function fetchQuotesParts(mois: string): Promise<QuotesParts> {
  return request<QuotesParts>(`${QUOTES_PARTS}?mois=${mois}`)
}

export function reprendreQuotesParts(data: {
  mois: string
  rubrique: number | null
  taux: string | null
}): Promise<Reprise> {
  return request<Reprise>(QUOTES_PARTS, { method: 'POST', body: data })
}
