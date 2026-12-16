import type { EtatPeriode } from '@/features/paie/api/periodes'
import { fetchFichier, request, type Fichier } from '@/shared/utils/http'

// The transfer orders of a closed month (specs/2026-12-16-bank-transfer). Amounts are decimal
// strings in USD.

export interface Somme {
  agents: number
  montant: string
}

export interface SommeBanque extends Somme {
  banque: number
  code: string
  nom: string
}

interface Paiement {
  bulletin: number
  agent: number
  matricule: string
  agent_nom: string
  montant: string
}

export interface VirementAFaire extends Paiement {
  banque_code: string
  numero_compte: string
  /** Another account waits for its validation, or "" (D12). */
  avis: string
}

export interface AgentEcarte extends Paiement {
  motif: string
  motif_libelle: string
  detail: string
}

export interface EtatVirements {
  jour: string
  /** net = vire + a_payer + ecarte (D16). */
  net: Somme
  vire: Somme
  a_payer: Somme
  ecarte: Somme
  /** Agents whose net pay is zero. */
  nuls: number
  banques: SommeBanque[]
  virements: VirementAFaire[]
  ecartes: AgentEcarte[]
}

export interface Ordre extends Somme {
  id: number
  numero: number
  jour: string
  le: string
  auteur: string | null
  banques: (SommeBanque & { retours: number })[]
}

export interface Virements {
  mois: string
  etat: EtatPeriode
  /** Why no order can be made, or "" (D8). */
  empechement: string
  /** Null before the closing is submitted. */
  etat_du_mois: EtatVirements | null
  ordres: Ordre[]
}

export interface LigneOrdre {
  id: number
  agent: number
  matricule: string
  agent_nom: string
  banque: number
  banque_code: string
  numero_compte: string
  montant: string
  retour: { motif: string; le: string; par: string | null; annulable: boolean } | null
}

const BASE = '/api/paie/virements/'

export function fetchVirements(mois: string): Promise<Virements> {
  return request<Virements>(`${BASE}?mois=${mois}`)
}

/** Refused when the number of agents or the amount is no longer the one read (D8). */
export function creerOrdre(mois: string, lu: Somme): Promise<{ id: number; numero: number }> {
  return request(BASE, {
    method: 'POST',
    body: { mois, agents: lu.agents, montant: lu.montant },
  })
}

export function fetchLignesOrdre(ordre: number): Promise<{ lignes: LigneOrdre[] }> {
  return request<{ lignes: LigneOrdre[] }>(`${BASE}${ordre}/`)
}

export function fetchFichierBanque(ordre: number, banque: number): Promise<Fichier> {
  return fetchFichier(`${BASE}${ordre}/fichiers/${banque}/`)
}

export function signalerRetour(ligne: number, motif: string): Promise<void> {
  return request<void>(`${BASE}retours/${ligne}/`, { method: 'POST', body: { motif } })
}

export function annulerRetour(ligne: number): Promise<void> {
  return request<void>(`${BASE}retours/${ligne}/`, { method: 'DELETE' })
}
